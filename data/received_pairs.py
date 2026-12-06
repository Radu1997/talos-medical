"""Pair real public clinical bundles with observed-treatment reference targets."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import date
import hashlib
import json
from pathlib import Path
import random

from onkorag.app.entrypoint import validate_patient_bundle
from onkorag.learning.metrics import digest

NAMES = {
    'OP': 'surgery',
    'CH': 'chemotherapy',
    'ST': 'radiotherapy',
    'HO': 'hormone therapy',
    'IM': 'immunotherapy',
    'ZS': 'targeted therapy',
    'SZ': 'stem-cell transplantation',
}


def baseline_input(bundle, index_date):
    """Strict snapshot: no treatment resources, mortality, or undated measurements."""
    cutoff = date.fromisoformat(index_date)
    clean = deepcopy(bundle)
    kept, removed = [], Counter()
    for entry in clean.get('entry', []):
        resource = entry['resource']
        kind = resource.get('resourceType')
        if kind == 'Patient':
            resource.pop('deceasedBoolean', None)
            resource.pop('deceasedDateTime', None)
            kept.append(entry)
        elif kind in {'Condition', 'Observation'}:
            timestamp = (
                resource.get('onsetDateTime')
                or resource.get('effectiveDateTime')
                or resource.get('effectivePeriod', {}).get('start')
            )
            try:
                before = bool(timestamp) and date.fromisoformat(timestamp[:10]) <= cutoff
            except (TypeError, ValueError):
                before = False
            if before:
                kept.append(entry)
            else:
                removed['undated_or_post_index_' + kind] += 1
        else:
            removed[kind or 'unknown'] += 1
    clean['entry'] = kept
    validate_patient_bundle(clean)
    return clean, dict(removed)


def generate(corpus, out, n=100, seed=42, max_labels=5):
    corpus, out = Path(corpus).resolve(), Path(out).resolve()
    if out.exists():
        raise ValueError('Output already exists; never overwrite datasets')
    if n < 20 or max_labels < 2:
        raise ValueError('Use at least 20 cases and two treatment classes')
    groups = defaultdict(list)
    with (corpus / 'index.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            if (
                row.get('label_quality') == 'explicit'
                and row.get('entity') not in (None, 'UNK')
                and row.get('label_source') == 'received_within_180d'
                and set((row.get('label') or '').split('+')) <= set(NAMES)
            ):
                groups[row['label']].append(row)
    classes = sorted((k for k in groups if len(groups[k]) >= 5), key=lambda k: (-len(groups[k]), k))[
        :max_labels
    ]
    if len(classes) < 2 or n % (5 * len(classes)):
        raise ValueError('Case count must be divisible by five times the selected class count')
    each = n // len(classes)
    rng = random.Random(seed)
    prepared = []
    donor_ids = set()
    for label in classes:
        pool = groups[label][:]
        rng.shuffle(pool)
        if len(pool) < each:
            raise ValueError('Insufficient distinct donors in ' + label)
        for i, row in enumerate(pool[:each]):
            pid = row['id']
            if pid in donor_ids:
                raise ValueError('Repeated source donor')
            donor_ids.add(pid)
            source = (corpus / 'bundles' / (pid + '.json')).resolve()
            if not source.is_relative_to(corpus / 'bundles'):
                raise ValueError('Unsafe source path')
            source_bytes = source.read_bytes()
            bundle = json.loads(source_bytes)
            codes = set()
            observed = []
            cutoff = date.fromisoformat(row['index_date'])
            for entry in bundle['entry']:
                r = entry['resource']
                if r.get('resourceType') != 'Procedure' or r.get('status') != 'completed':
                    continue
                when = r.get('performedDateTime')
                if when and (date.fromisoformat(when[:10]) - cutoff).days > 180:
                    continue
                cc = {
                    c['code']
                    for c in r.get('code', {}).get('coding', [])
                    if c.get('system') == 'urn:onkorag:obds-therapieart'
                }
                if cc:
                    codes.update(cc)
                    observed.append(r)
            if codes != set(label.split('+')):
                raise ValueError('Indexed label disagrees with observed Procedures: ' + pid)
            clean, removed = baseline_input(bundle, row['index_date'])
            split = (
                'train'
                if i < each * 2 // 5
                else 'calibration'
                if i < each * 3 // 5
                else 'claim_calibration'
                if i < each * 4 // 5
                else 'test'
            )
            reference = {
                'resourceType': 'CarePlan',
                'id': pid + '-received',
                'status': 'completed',
                'intent': 'plan',
                'title': 'Derived received-treatment reference; not an MTB decision',
                'subject': {'reference': 'Patient/' + pid},
                'activity': [
                    {
                        'detail': {
                            'status': 'completed',
                            'code': {
                                'coding': [
                                    {'system': 'urn:onkorag:obds-therapieart', 'code': c}
                                    for c in sorted(codes)
                                ],
                                'text': label,
                            },
                            'description': 'Recorded received treatment: '
                            + ', '.join(NAMES[c] for c in sorted(codes))
                            + '.',
                        }
                    }
                ],
                'note': [
                    {
                        'text': 'Evaluation target derived from completed Procedure records. No clinician-authored plan narrative is available.'
                    }
                ],
            }
            record = {
                'id': pid,
                'donor_id': pid,
                'split': split,
                'reference_kind': 'received_treatment',
                'bundle': 'bundles/' + pid + '.json',
                'reference_careplan': 'references/' + pid + '.json',
                'input_sha256': digest(clean),
                'source_path': str(source),
                'source_sha256': hashlib.sha256(source_bytes).hexdigest(),
                'source_project': row.get('project'),
                'label_source': row['label_source'],
                'index_date': row['index_date'],
                'excluded_input_resources': removed,
                'observed_procedures': 'observed/' + pid + '.json',
                'undated_target_procedures': sum(not r.get('performedDateTime') for r in observed),
            }
            prepared.append((record, clean, reference, observed))
    out.mkdir(parents=True)
    for folder in ('bundles', 'references', 'observed'):
        (out / folder).mkdir()

    def write(name, value):
        (out / name).write_text(
            json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8'
        )

    for record, bundle, reference, observed in prepared:
        write(record['bundle'], bundle)
        write(record['reference_careplan'], reference)
        write(record['observed_procedures'], observed)
    manifest = {
        'schema': 'paired-careplans/v1',
        'dataset_kind': 'received_treatment_proxy',
        'seed': seed,
        'n_cases': len(prepared),
        'reference_target': 'observed treatment modalities',
        'selection': 'Balanced sampling from the most frequent explicit treatment combinations',
        'selected_labels': classes,
        'eligible_class_counts': {k: len(groups[k]) for k in classes},
        'split_counts': dict(Counter(r['split'] for r, *_ in prepared)),
        'limitations': [
            'Real public clinical records converted to FHIR; not native hospital FHIR.',
            'Absolute dates are synthetic anchors; relative dates come from source data.',
            'Received treatment is the reference label, not evidence of benefit or an MTB recommendation.',
            'Source labeling includes undated received treatments; the 180-day window is unverified for these.',
            'Undated measurements, imaging and all treatment resources excluded from prediction inputs.',
            'Reference narrative is a deterministic summary of modality codes, not clinician-authored text.',
            'Balanced selection changes prevalence; coverage applies only under matching sampling assumptions.',
        ],
        'pairs': [r for r, *_ in prepared],
    }
    write('pairs.json', manifest)
    return {k: v for k, v in manifest.items() if k != 'pairs'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corpus', default='data/corpus')
    parser.add_argument('--out', default='data/received-treatment-pairs')
    parser.add_argument('--n', type=int, default=100)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--max-labels', type=int, default=5)
    args = parser.parse_args(argv)
    print(json.dumps(generate(args.corpus, args.out, args.n, args.seed, args.max_labels), indent=2))


if __name__ == '__main__':
    main()
