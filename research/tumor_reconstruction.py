"""Fit study-specific protein baselines and forward-simulate tissue section artefacts."""
import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import tempfile

import numpy as np

from onkorag.development import tissue_sim_3d as tissue
from onkorag.integrations import alphagenome_annotation
from onkorag.research import reconstruction_evidence as evidence
from onkorag.research.atomic_io import write_json


FEATURES = ('cna', 'mrna', 'methylation', 'recorded_target_variants',
            'canonical_fold_neighbors_8A')


def partition(study, patient, seed):
    key = json.dumps([study, patient, seed]).encode()
    return 'test' if int.from_bytes(hashlib.sha256(key).digest()[:4], 'big') % 5 == 0 else 'train'


def feature_row(sample, fold_map):
    variants = sample['variants']
    neighbors = [fold_map[v['proteinChange']]['neighbors_8A'] for v in variants if v['proteinChange'] in fold_map]
    return [sample['assays'].get(key, np.nan) for key in FEATURES[:3]] + [
        len(variants), np.mean(neighbors) if neighbors else np.nan]


def regulatory_benchmark(rows, study, seed):
    """Unfitted association on held-out carriers. Collapse repeated specimens per patient."""
    from scipy.stats import spearmanr
    patients = {}
    for row in rows.values():
        if partition(study, row['patient'], seed) != 'test' or 'mrna' not in row['assays']:
            continue
        scores = [v['rna_track_score'] for v in row['variants'] if 'rna_track_score' in v]
        if scores:
            patients.setdefault(row['patient'], []).append((max(scores, key=abs), row['assays']['mrna']))
    pairs = np.array([np.median(points, axis=0) for points in patients.values()])
    rho = None
    if len(pairs) >= 3 and np.all(np.ptp(pairs, axis=0) > 0):
        rho = float(spearmanr(pairs[:, 0], pairs[:, 1]).statistic)
    return {'endpoint': 'between-patient association of predicted variant RNA effect with bulk tumor RNA',
            'heldout_scored_patients_with_rna': len(pairs), 'spearman_rho': rho,
            'interpretation': 'Exploratory association. Bulk RNA is confounded by cell mixture, copy number and other variants.',
            'certification_status': 'external_review_required', 'used_in_model_training': False}


def fit_protein(rows, study, fold_map, seed):
    ids = sorted(sid for sid, s in rows.items() if s['variants'] or s['assays'].keys() & set(FEATURES[:3]))
    x = np.array([feature_row(rows[sid], fold_map) for sid in ids], dtype=float).reshape(-1, len(FEATURES))
    y = np.array([rows[sid]['assays'].get('protein', np.nan) for sid in ids])
    splits = np.array([partition(study, rows[sid]['patient'], seed) for sid in ids], dtype=str)
    train = (splits == 'train') & np.isfinite(y)
    patients = {rows[sid]['patient'] for sid, selected in zip(ids, train) if selected}
    report = {'features': list(FEATURES), 'eligible_specimens': len(ids), 'train_pairs': int(train.sum()),
              'train_patients': len(patients)}
    if len(patients) < 8:
        return {**report, 'status': 'insufficient_paired_training_patients'}, []
    means = np.divide(np.nansum(x[train], axis=0), np.maximum(np.isfinite(x[train]).sum(axis=0), 1))
    filled = np.where(np.isfinite(x), x, means)
    scale = filled[train].std(axis=0)
    scale[scale == 0] = 1
    design = np.column_stack(((filled - means) / scale, ~np.isfinite(x)))
    center = design[train].mean(axis=0)
    design -= center
    baseline = float(y[train].mean())
    xt = design[train]
    weights = np.linalg.solve(xt.T @ xt + np.eye(xt.shape[1]), xt.T @ (y[train] - baseline))
    predicted = baseline + design @ weights
    test = (splits == 'test') & np.isfinite(y)
    report.update(status='fitted', train_mean=baseline, train_protein_sd=float(y[train].std()),
                  train_feature_means=means.tolist(), train_feature_scales=scale.tolist(),
                  design_center=center.tolist(), weights=weights.tolist(), ridge_penalty=1,
                  test_pairs=int(test.sum()), test_patients=len({rows[s]['patient'] for s,t in zip(ids,test) if t}),
                  test_mae=float(np.abs(predicted[test]-y[test]).mean()) if test.any() else None,
                  test_baseline_mae=float(np.abs(baseline-y[test]).mean()) if test.any() else None)
    predictions = [{'sample': sid, 'patient': rows[sid]['patient'], 'split': str(splits[i]),
                    'predicted': float(predicted[i]), 'observed': float(y[i]) if np.isfinite(y[i]) else None,
                    'features': dict(zip(FEATURES, [float(v) if np.isfinite(v) else None for v in x[i]]))}
                   for i, sid in enumerate(ids)]
    return report, predictions


def simulate(path, sample, gene, predicted, train_sd, size, steps, seed, *, fraction=None, compartment_levels=None):
    radius = size / 4
    if fraction is not None:
        # Match the requested fraction on the discrete cube, including clipped spheres.
        dist2 = (np.arange(size) - (size - 1) / 2) ** 2
        distances = np.sqrt(dist2[:, None, None] + dist2[None, :, None] + dist2[None, None, :])
        radius = float(np.quantile(distances, fraction)) + 1e-8
    model = tissue.CellularPotts3D(size=size, rng_seed=seed, initial_tumour_radius=radius)
    # Variant labels allocate model clones. Growth/adhesion use the same prior for each.
    model.seed([{'gene': gene, 'hgvs': v['proteinChange'], 'effect': tissue.DEFAULT_EFFECT}
                for v in sample['variants']])
    model.run(steps, snapshot_every=steps)
    labels = np.zeros(model.lattice.max()+1, dtype=np.uint8)
    for cell_id, cell in model.cells.items():
        labels[cell_id] = cell['type']
    labels = labels[model.lattice]
    tumour = (labels == tissue.TUMOUR).astype(float)
    # An additive contrast in the native assay scale preserves the predicted bulk mean.
    field = predicted + train_sd * (tumour - tumour.mean())
    if compartment_levels is not None:
        background, viable = compartment_levels
        intensity = background + (viable - background) * tumour
        field = predicted + np.log2(intensity / intensity.mean())
    rng = np.random.default_rng(seed)
    z = int(rng.integers(1, size-1))
    section = field[z-1:z+2].mean(axis=0)
    if compartment_levels is not None:
        section = np.log2(np.exp2(field[z-1:z+2]).mean(axis=0))
    noisy = section + rng.normal(0, 0.1 * train_sd, section.shape)
    np.savez_compressed(path, tissue_class=labels, oxygen=model.oxygen.astype('float32'),
                        protein_field=field.astype('float32'), section_z=z,
                        section=section.astype('float32'), noisy_section=noisy.astype('float32'))
    return {'file': path.name, 'section_z': z, 'seed': seed, 'sha256': evidence.digest(path),
            'initial_radius_lattice_units': radius, 'simulated_viable_fraction': float(tumour.mean())}


def run(source, out, gene, *, folds=(), track=None, seed=7, size=24, steps=12, volumes=3):
    if not gene.strip() or size < 8 or steps < 1 or volumes < 0:
        raise ValueError('Specify a gene, size >= 8, steps >= 1 and volumes >= 0')
    study, profiles, rows, inputs = evidence.read_study(source, gene)
    fold_map = {}
    for path in folds:
        fold = evidence.canonical_fold(path)
        if fold['gene'] != gene or fold['change'] in fold_map:
            raise ValueError('Each fold must describe a distinct substitution in the selected gene')
        fold_map[fold['change']] = fold
    adapter_hash = evidence.digest(Path(alphagenome_annotation.__file__))

    @lru_cache(maxsize=256)
    def cached_score(chromosome, position, ref, alt):
        variant = dict(chromosome=chromosome, position=position, ref=ref, alt=alt)
        identity = ['GRCh38', variant, gene, track, adapter_hash, importlib.metadata.version('alphagenome')]
        cache_key = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        cache = out / 'alphagenome-cache' / (cache_key + '.json')
        if cache.exists():
            return json.loads(cache.read_bytes())
        response = alphagenome_annotation.predict(variant, {'key': os.environ['ALPHAGENOME_API_KEY'], 'rna_only': True})
        selected = {'tracks': [t for t in response['tracks'] if t.get('gene_name') == gene and t.get('track') == track]}
        write_json(cache, selected)
        return selected

    def score(snv):
        return cached_score(*(snv[k] for k in ('chromosome', 'position', 'ref', 'alt')))

    work = {'study': study['studyId'], 'cancer_type': study.get('cancerTypeId'), 'gene': gene,
            'profiles': profiles, 'inputs_sha256': inputs, 'canonical_folds': fold_map, 'rna_track': track,
            'seed': seed, 'size': size, 'steps': steps, 'max_volumes': volumes,
            'source_code': {m.__name__: evidence.digest(Path(m.__file__)) for m in
                            (evidence, tissue, alphagenome_annotation)}, 'numpy': np.__version__,
            'harness_sha256': evidence.digest(Path(__file__))}
    out.mkdir(parents=True, exist_ok=True)
    # Include the selected live scores in the run identity in case the service changes.
    statuses = Counter()
    annotations = {}
    for sid, sample in rows.items():
        variants = sample['variants']
        evidence.regulatory_features(variants, gene, track, score if track else None)
        statuses.update(v['alphagenome_status'] for v in variants)
        if variants:
            annotations[sid] = variants
    work['variants_sha256'] = hashlib.sha256(json.dumps(annotations, sort_keys=True).encode()).hexdigest()
    key = hashlib.sha256(json.dumps(work, sort_keys=True).encode()).hexdigest()[:24]
    result = out / key
    def verified():
        manifest = json.loads((result / 'report.json').read_bytes())
        if manifest['run'] != work or not all(evidence.digest(result / f) == h for f,h in manifest['files'].items()):
            raise ValueError(f'Existing reconstruction failed integrity check: {result}')
        return result
    if result.exists():
        return verified()
    model, predictions = fit_protein(rows, study['studyId'], fold_map, seed)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        stage = Path(temp) / 'result'
        stage.mkdir()
        (stage / 'variants.json').write_text(json.dumps(annotations), encoding='utf8')
        with (stage / 'predictions.jsonl').open('w', encoding='utf8') as stream:
            for prediction in predictions:
                stream.write(json.dumps(prediction, allow_nan=False) + '\n')
        generated = []
        for prediction in predictions:
            sample = rows[prediction['sample']]
            if len(generated) >= volumes:
                break
            if prediction['split'] != 'test' or 'solid' not in (sample['sample_type'] or '').lower():
                continue
            item = simulate(stage / f'tissue-{len(generated)+1}.npz', sample, gene, prediction['predicted'],
                            model['train_protein_sd'], size, steps, seed+len(generated))
            generated.append({**item, 'sample': prediction['sample']})
        report = {'run': work, 'model': model, 'alphagenome_status': dict(statuses), 'volumes': generated,
                  'regulatory_benchmark': regulatory_benchmark(rows, study['studyId'], seed),
                  'fold_matched_specimens':sum(any(v['proteinChange'] in fold_map for v in r['variants'])
                                               for r in rows.values()),
                  'volume_assumptions': {'axes': 'zyx, uncalibrated lattice units', 'classes': tissue.CELL_TYPE_NAMES,
                      'contrast': 'viable tumour +1 training protein SD relative to background; centered on bulk estimate',
                      'section': 'mean over 3 lattice planes; Gaussian noise SD 0.1 training protein SD'},
                  'files': {p.name: evidence.digest(p) for p in stage.iterdir()}}
        (stage / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf8')
        try:
            stage.rename(result)
        except OSError:
            if not result.is_dir():
                raise
    return verified()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Study/source directory, or crawler root with --ready-studies')
    parser.add_argument('--ready-studies', action='store_true', help='Process studies with molecular fetch receipts')
    parser.add_argument('--gene', required=True)
    parser.add_argument('--out', type=Path, default=Path('artifacts/reconstruction'))
    parser.add_argument('--fold', action='append', type=Path, default=[], help='Canonical mutant Boltz result.json')
    parser.add_argument('--rna-track', help='Enable live AlphaGenome for this exact RNA_SEQ track')
    parser.add_argument('--size', type=int, default=24)
    parser.add_argument('--steps', type=int, default=12)
    parser.add_argument('--seed', type=int, default=7)
    parser.add_argument('--volumes', type=int, default=3)
    parser.add_argument('--slide-cellularity', type=Path, help='GDC slide metadata for tissue calibration on TCGA breast RPPA')
    args = parser.parse_args(argv)
    sources = ([p.parent for p in sorted(args.source.glob('*/source/modality-fetch.json'))]
               if args.ready_studies else [args.source])
    if not sources:
        parser.exit(1, 'No completed molecular fetch receipts found.\n')
    failures = []
    for source in sources:
        try:
            result = run(source, args.out, args.gene, folds=args.fold, track=args.rna_track,
                         seed=args.seed, size=args.size, steps=args.steps, volumes=args.volumes)
            print(result / 'report.json', flush=True)
            if args.slide_cellularity:
                from onkorag.research.tissue_calibration import calibrate
                print(calibrate(result, args.slide_cellularity, volumes=args.volumes), flush=True)
        except (ValueError, KeyError, OSError, ImportError) as exc:
            failures.append(f'{source}: {exc}')
    if failures:
        parser.exit(1, '\n'.join(failures) + '\n')


if __name__ == '__main__':
    main()
