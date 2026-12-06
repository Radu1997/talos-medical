"""Reproducible paired FHIR fixtures, not clinician decisions or medical evidence."""
import argparse
import json
from pathlib import Path
import random

from onkorag.core.domain import PatientCase, Variant
from onkorag.data.synthetic import make_bundle
from onkorag.learning.metrics import digest


def generate(out, n=100, seed=42):
    if n < 20 or n % 10:
        raise ValueError('Use a multiple of 10 with at least 20 cases')
    out = Path(out)
    if out.exists():
        raise ValueError('Output already exists; fixtures never overwrite existing data')
    out.mkdir(parents=True)
    (out / 'bundles').mkdir()
    (out / 'references').mkdir()
    def write(path, data):
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    evidence = []
    for code in ('OP', 'CH'):
        evidence.append({'id': 'fixture-' + code, 'source': 'Synthetic software-test fixture; not clinical evidence',
            'text': f'Synthetic colon cancer fixture: {code} is the designated reference action for this test case.',
            'entity': 'C18', 'therapy_codes': [code]})
    (out / 'evidence.jsonl').write_text('\n'.join(json.dumps(c) for c in evidence) + '\n', encoding='utf-8')
    rows = []
    partitions = [('train', n * 4 // 10), ('calibration', n // 5),
                  ('claim_calibration', n // 5), ('test', n // 5)]
    rng = random.Random(seed)
    for split, count in partitions:
        for i in range(count):
            code = 'OP' if i % 2 else 'CH'
            pid = f'fixture-{split}-{i:04d}'.replace('_', '-')
            # Deliberately simple learnable fixture pattern, not a clinical decision rule.
            case = PatientCase(pid, icd10='C18.9', uicc_stage='II' if code == 'OP' else 'IV',
                t='T2' if code == 'OP' else 'T4', n='N0' if code == 'OP' else 'N1',
                m='M0' if code == 'OP' else 'M1', age_at_dx=rng.randint(45, 80),
                biomarkers={'MSI': 'MSS'}, variants=[Variant('KRAS', hgvs_p='p.G12D')])
            bundle = make_bundle(case, pid, rng)
            bundle['meta'] = {'tag': [{'system': 'urn:onkorag:data-provenance', 'code': 'synthetic-test-only'}]}
            reference = {'resourceType': 'CarePlan', 'id': pid + '-plan',
                'meta': bundle['meta'], 'status': 'draft', 'intent': 'proposal',
                'subject': {'reference': 'Patient/' + pid},
                'activity': [{'detail': {'status': 'not-started',
                    'code': {'coding': [{'system': 'urn:onkorag:obds-therapieart', 'code': code}], 'text': code},
                    'description': next(c['text'] for c in evidence if c['therapy_codes'] == [code])}}]}
            write(out / 'bundles' / f'{pid}.json', bundle)
            write(out / 'references' / f'{pid}.json', reference)
            rows.append({'id': pid, 'donor_id': pid, 'split': split,
                'reference_kind': 'synthetic_careplan', 'bundle': f'bundles/{pid}.json',
                'reference_careplan': f'references/{pid}.json', 'input_sha256': digest(bundle)})
    write(out / 'pairs.json', {'schema': 'paired-careplans/v1', 'dataset_kind': 'synthetic_test_only',
        'seed': seed, 'n_cases': n, 'clinical_ground_truth': False,
        'description': 'Deterministic software-test targets. No clinician review or clinical recommendations.', 'pairs': rows})
    (out / 'README.md').write_text(
        '# Synthetic paired test dataset\n\n100% artificial software-test fixtures. Reference plans and evidence '
        'are invented test targets, not clinician MTB decisions or medical literature.\n\n'
        + '\n'.join(f'- {split}: {count}' for split, count in partitions)
        + '\n\nUse --mock and --literature-jsonl data/paired-careplans/evidence.jsonl. '
        'Do not mix this evidence with the public literature corpus. No factuality review labels are supplied.\n', encoding='utf-8')
    return out / 'pairs.json'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', default='data/paired-careplans')
    parser.add_argument('--n', type=int, default=100)
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args(argv)
    print(generate(args.out, args.n, args.seed))


if __name__ == '__main__':
    main()
