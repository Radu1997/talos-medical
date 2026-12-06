"""Fit molecular-to-cellularity and two-compartment RPPA models on linked TCGA specimens."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import tempfile

import numpy as np
from scipy.optimize import lsq_linear
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from onkorag.research.reconstruction_evidence import digest
from onkorag.research.tumor_reconstruction import simulate


def tissue_labels(path):
    """Pool slides at the resolution of the supplied TCGA barcode."""
    data = json.loads(path.read_bytes())['data']
    if len(data['hits']) != data['pagination']['total']:
        raise ValueError('GDC cases response is incomplete')
    labels = {}
    for case in data['hits']:
        by_sample = defaultdict(list)
        for sample in case.get('samples', []):
            vial = sample['submitter_id']
            if not re.fullmatch(re.escape(case['submitter_id']) + r'-\d{2}[A-Z]', vial):
                continue
            slides = {}
            for portion in sample.get('portions', []):
                for slide in portion.get('slides', []):
                    value = slide.get('percent_tumor_cells')
                    if value is not None and 0 <= float(value) <= 100:
                        slides[slide['submitter_id']] = float(value) / 100
            by_sample[vial[:-1]].append((vial, slides))
            if slides:
                labels[vial] = {'vials': [vial], 'slides': slides, 'fraction': float(np.median(list(slides.values())))}
        for sid, vials in by_sample.items():
            slides = {slide: value for _, group in vials for slide, value in group.items()}
            if slides:
                labels[sid] = {'vials': sorted(v for v, group in vials if group), 'slides': slides,
                               'fraction': float(np.median(list(slides.values())))}
    return labels


def errors(truth, predicted):
    return float(np.mean(np.abs(truth - predicted))) if len(truth) else None


def paired_mae_difference(rows, difference):
    """Patient-cluster bootstrap for the change in mean per-patient absolute error."""
    grouped = defaultdict(list)
    for row, delta in zip((r for r in rows if r['split'] == 'test'), difference, strict=True):
        grouped[row['patient']].append(delta)
    deltas = np.array([np.mean(group) for group in grouped.values()])
    rng = np.random.default_rng(42)
    draws = [rng.choice(deltas, size=len(deltas), replace=True).mean() for _ in range(1000)]
    return {'mean':float(deltas.mean()), 'bootstrap_95_percent':np.quantile(draws,[0.025,0.975]).tolist()}


def fit(records, labels):
    rows = [r for r in records if r['sample'] in labels and r['observed'] is not None]
    patients = {'train': set(), 'test': set()}
    for r in rows:
        patients[r['split']].add(r['patient'])
        if not all(v.startswith(r['patient'] + '-') for v in labels[r['sample']]['vials']):
            raise ValueError('Slide belongs to another patient')
    if patients['train'] & patients['test']:
        raise ValueError('Patient appears in both partitions')
    if len(patients['train']) < 8 or not patients['test']:
        raise ValueError('Too few distinct patients with matched slide and protein measurements')
    f = np.array([labels[r['sample']]['fraction'] for r in rows])
    log_signal = np.array([r['observed'] for r in rows])
    train = np.array([r['split'] == 'train' for r in rows])
    test = ~train
    # Positive allowlist: provider API scores are evaluation-only.
    measured_features = ('cna', 'mrna', 'methylation', 'recorded_target_variants', 'canonical_fold_neighbors_8A')
    names = [*measured_features, 'observed_log2_RPPA']
    x = np.array([[r['features'][k] for k in measured_features] + [r['observed']] for r in rows], dtype=float)
    if f[train].std() < 1e-6:
        raise ValueError('Training cellularity lacks the variation required to estimate compartment contrast')
    ablations = {}
    for mode, columns in [('molecular_without_protein', slice(None, -1)), ('molecular_with_protein', slice(None))]:
        design = x[:, columns]
        model = make_pipeline(SimpleImputer(strategy='mean', add_indicator=True, keep_empty_features=True),
                              StandardScaler(), Ridge(alpha=1))
        model.fit(design[train], f[train])
        estimated = np.clip(model.predict(design), 0, 1)
        ablations[mode] = {'test_mae_fraction': errors(f[test], estimated[test]),
                           'input_features': names[columns],
                           'imputation_means': model[0].statistics_.tolist(),
                           'indicator_features': model[0].indicator_.features_.tolist(),
                           'feature_centers': model[1].mean_.tolist(), 'feature_scales': model[1].scale_.tolist(),
                           'intercept': float(model[-1].intercept_), 'weights': model[-1].coef_.tolist()}
    # Model relative intensity as the volume-weighted mixture of two cohort-level signals.
    # RPPA log2 ratios must be linearized before mixing.
    basis = np.column_stack((1 - f, f))
    solution = lsq_linear(basis[train], np.exp2(log_signal[train]), bounds=(1e-8, np.inf))
    if not solution.success:
        raise ValueError('RPPA mixture fit did not converge')
    levels = solution.x
    mixture_log = np.log2(basis @ levels)
    report = {'train_patients': len(patients['train']), 'test_patients': len(patients['test']),
              'train_specimens': int(train.sum()), 'test_specimens': int(test.sum()),
              'cellularity_models': ablations,
              'cellularity_baseline_mae_fraction': errors(f[test], np.full(test.sum(), f[train].mean())),
              'cellularity_mae_difference_model_minus_baseline': paired_mae_difference(
                  rows, np.abs(f[test]-estimated[test])-np.abs(f[test]-f[train].mean())),
              'training_fraction_range': [float(f[train].min()), float(f[train].max())],
              'background_viable_relative_intensities': levels.tolist(),
              'mixture_test_mae_log2_given_observed_cellularity': errors(log_signal[test], mixture_log[test]),
              'protein_baseline_mae_log2': errors(log_signal[test], np.full(test.sum(), log_signal[train].mean()))}
    predictions = [{**{k:r[k] for k in ('sample','patient','split')}, 'molecular_bulk_prediction':r['predicted'],
                    'observed_protein_log2':r['observed'], 'observed_tumor_cell_fraction':float(f[i]),
                    'predicted_tumor_cell_fraction':float(estimated[i]), 'vials':labels[r['sample']]['vials'],
                    'slide_fractions': labels[r['sample']]['slides']}
                   for i,r in enumerate(rows)]
    return report, predictions


def calibrate(run_dir, slide_data, volumes=3):
    if volumes < 0:
        raise ValueError('volumes must be nonnegative')
    run_dir = Path(run_dir)
    if run_dir.is_file():
        run_dir = run_dir.parent
    source = json.loads((run_dir/'report.json').read_bytes())
    settings = source['run']
    if settings['profiles'].get('protein') != 'brca_tcga_pan_can_atlas_2018_rppa':
        raise ValueError('Calibration currently requires the TCGA breast log2 RPPA profile')
    for name in ('variants.json', 'predictions.jsonl'):
        if digest(run_dir/name) != source['files'][name]:
            raise ValueError(f'Input checksum mismatch for {name}')
    labels = tissue_labels(slide_data)
    with (run_dir/'predictions.jsonl').open(encoding='utf8') as stream:
        inputs = [json.loads(line) for line in stream]
    if 'rna_track_score' in source['model'].get('features', []) and any(
            r['features'].get('rna_track_score') is not None for r in inputs):
        raise ValueError('Refit upstream bulk predictions with AlphaGenome scores excluded from training')
    report, predictions = fit(inputs, labels)
    variants = json.loads((run_dir/'variants.json').read_bytes())
    identity = {'molecular_report_sha256': digest(run_dir/'report.json'), 'gdc_metadata_sha256': digest(slide_data),
                'model_code_sha256': digest(Path(__file__)), 'simulator_sha256':digest(Path(simulate.__code__.co_filename)),
                'volume_count_limit':volumes}
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:16]
    target = run_dir / ('cellularity-' + key)
    def verified():
        saved = json.loads((target/'report.json').read_bytes())
        if saved['inputs'] != identity or any(digest(target/f) != h for f,h in saved['files'].items()):
            raise ValueError('Saved tissue calibration failed integrity check')
        return target/'report.json'
    if target.exists():
        return verified()
    with tempfile.TemporaryDirectory(dir=run_dir) as tmp:
        stage = Path(tmp)/'stage'
        stage.mkdir()
        outputs = []
        for row in (r for r in predictions if r['split'] == 'test'):
            if len(outputs) >= volumes:
                break
            output = simulate(stage / f'tissue-{len(outputs)+1}.npz', {'variants':variants.get(row['sample'], [])},
                              settings['gene'], row['molecular_bulk_prediction'], source['model']['train_protein_sd'],
                              settings['size'], settings['steps'], settings['seed'] + len(outputs),
                              fraction=row['predicted_tumor_cell_fraction'],
                              compartment_levels=report['background_viable_relative_intensities'])
            outputs.append({**output, 'sample':row['sample'],
                            'observed_tumor_cell_fraction': row['observed_tumor_cell_fraction'],
                            'predicted_tumor_cell_fraction': row['predicted_tumor_cell_fraction']})
        with (stage/'predictions.jsonl').open('w', encoding='utf8') as stream:
            for row in predictions:
                stream.write(json.dumps(row, allow_nan=False) + '\n')
        report.update(inputs=identity, volumes=outputs,
                      source_endpoint='https://api.gdc.cancer.gov/cases',
                      target='Median GDC percent_tumor_cells / 100 across slides sharing the assay sample barcode; sample-level joins may span vials.',
                      assumptions=['Tumor cell fraction approximates viable voxel fraction under equal cell volumes.',
                                   'RPPA relative intensity mixes linearly across two effective compartments.',
                                   'Cell packing, geometry, oxygen dynamics and section noise remain simulated.'],
                      files={p.name:digest(p) for p in stage.iterdir()})
        (stage/'report.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf8')
        try:
            stage.rename(target)
        except OSError:
            if not target.is_dir():
                raise
    return verified()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--slide-cellularity', required=True, type=Path)
    parser.add_argument('--volumes', default=3, type=int)
    args = parser.parse_args()
    print(calibrate(args.run, args.slide_cellularity, args.volumes))
