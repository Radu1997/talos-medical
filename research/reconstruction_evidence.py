"""Specimen-linked evidence from a completed cBioPortal crawler snapshot."""
import hashlib
import json
import math

import numpy as np

from onkorag.imaging.fold_features import burial_count
from onkorag.integrations.snv_contract import normalize_snv
from onkorag.core.artifacts import file_sha256 as digest


def read_study(source, gene):
    counts_file = source / 'modality-fetch.json'
    fingerprints = {}

    def read_json(path):
        body = path.read_bytes()
        fingerprints[path.name] = hashlib.sha256(body).hexdigest()
        return json.loads(body)

    receipt = read_json(counts_file)
    study = read_json(source / 'study.json')
    samples = read_json(source / 'samples.json')
    study_id = study['studyId']
    records = {}
    for sample in samples:
        sid = sample['sampleId']
        if sample.get('studyId', study_id) != study_id or sid in records:
            raise ValueError(f'Inconsistent sample roster at {sid}')
        records[sid] = {'patient': sample['patientId'], 'sample_type': sample.get('sampleType'),
                        'variants': [], 'assays': {}}
    for modality in ('mutation', 'cna', 'mrna', 'methylation', 'protein'):
        if modality not in receipt['modality']:
            continue
        path = source / ('mutations.jsonl' if modality == 'mutation' else modality + '.jsonl')
        expected = receipt['modality'][modality]
        profile = receipt['profiles'][modality]
        sha = hashlib.sha256()
        count = 0
        with path.open('rb') as stream:
            for line in stream:
                sha.update(line)
                if not line.strip():
                    continue
                row = json.loads(line)
                count += 1
                if row.get('studyId') != study_id or row.get('molecularProfileId') != profile:
                    raise ValueError(f'Study or assay profile mismatch in {path.name} line {count}')
                if (row.get('gene') or {}).get('hugoGeneSymbol', row.get('hugoGeneSymbol')) != gene:
                    continue
                sample = records[row['sampleId']]
                if row.get('patientId', sample['patient']) != sample['patient']:
                    raise ValueError(f'Patient mismatch in {path.name} line {count}')
                if modality == 'mutation':
                    sample['variants'].append({k: row.get(k) for k in (
                        'chr', 'ncbiBuild', 'startPosition', 'endPosition', 'referenceAllele',
                        'variantAllele', 'proteinChange', 'refseqMrnaId')})
                else:
                    if row.get('value') in (None, '', 'NA', 'NaN'):
                        continue
                    value = float(row['value'])
                    if not math.isfinite(value):
                        continue
                    assays = sample['assays']
                    if modality in assays and assays[modality] != value:
                        raise ValueError(f'Ambiguous {profile} measurement for {row["sampleId"]}/{gene}')
                    assays[modality] = value
        if count != expected:
            raise ValueError(f'{path.name} contains {count} records, crawler receipt specifies {expected}')
        fingerprints[path.name] = sha.hexdigest()
    if json.loads(counts_file.read_bytes()) != receipt:
        raise ValueError('Crawler receipt changed during ingestion')
    return study, receipt['profiles'], records, fingerprints


def regulatory_features(variants, gene, track, predictor):
    """Score only normalized human GRCh38 SNVs and an explicitly selected RNA track."""
    for row in variants:
        build = row['ncbiBuild']
        if build not in ('hg38', 'GRCh38', 'GRCh38/hg38'):
            row['alphagenome_status'] = 'requires_verified_GRCh38_coordinates'
            continue
        try:
            snv = normalize_snv({
                'referenceSeq': {'genomeBuild': 'GRCh38', 'chromosome': {'text': row['chr']}},
                'coordinateSystem': 1, 'variant': [{'start': row['startPosition'], 'end': row['endPosition'],
                    'referenceAllele': row['referenceAllele'], 'observedAllele': row['variantAllele']}]})
        except ValueError:
            row['alphagenome_status'] = 'unsupported_allele'
            continue
        if predictor is None:
            row['alphagenome_status'] = 'disabled'
            continue
        tracks = predictor(snv)['tracks']
        values = [t['quantile_score'] for t in tracks if t.get('gene_name') == gene
                  and t.get('track') == track and str(t.get('modality')).upper().split('.')[-1] == 'RNA_SEQ'
                  and t.get('quantile_score') is not None and math.isfinite(t['quantile_score'])]
        row['alphagenome_status'] = 'scored' if values else 'no_matching_rna_track'
        if values:
            row['rna_track_score'] = float(np.median(values))


def canonical_fold(path):
    """Summarize an existing canonical mutant Boltz result at the substituted residue."""
    result = json.loads(path.read_bytes())
    if (result.get('status') != 'completed' or result.get('structure_kind') != 'single_variant_mutant_prediction'
            or not str(result.get('model_version', '')).lower().startswith('boltz')):
        raise ValueError(f'Expected a completed single-variant Boltz prediction in {path}')
    mutation = result['mutation']
    provenance = result['provenance']
    residues = [r for r in result['backbone'] if r['chain'] == 'A' and not r.get('insertion_code')]
    target = [i for i, r in enumerate(residues) if r['residue'] == mutation['residue']]
    coords = np.array([r['xyz'] for r in residues])
    if len(target) != 1 or coords.shape != (len(residues), 3) or not np.isfinite(coords).all():
        raise ValueError('Ambiguous Boltz residue or invalid coordinates')
    amino_acids = dict(zip('ALA CYS ASP GLU PHE GLY HIS ILE LYS LEU MET ASN PRO GLN ARG SER THR VAL TRP TYR'.split(),
                           'ACDEFGHIKLMNPQRSTVWY', strict=True))
    if (amino_acids.get(residues[target[0]]['amino_acid']) != mutation['alternate']
            or mutation['label'] != f"{mutation['reference']}{mutation['residue']}{mutation['alternate']}"):
        raise ValueError('Boltz residue disagrees with mutation provenance')
    return {'gene': provenance['gene'], 'change': mutation['label'], 'job': result['job_id'],
            'model_version': result['model_version'], 'protein_id': provenance['protein_id'],
            'mutant_sequence_sha256': provenance['mutant_sequence_sha256'],
            'neighbors_8A': burial_count(coords, target[0]), 'sha256': digest(path)}
