"""Select observed GDC cohorts and assign reproducible patient partitions."""

import hashlib
import json


def select_cohorts(root, limit):
    """Choose one GDC study per cancer type by observed label coverage before fitting."""
    ranked = []
    for path in root.glob('*/manifest.json'):
        info = json.loads(path.read_bytes())
        n = info['resources'].get('CarePlan', 0)
        if info['study'].endswith('_gdc') and n and info.get('cancer_type_id'):
            ranked.append((n, info['study'], info['cancer_type_id'], path, info))
    selected, cancer_types = [], set()
    for _, _, cancer, path, info in sorted(ranked, key=lambda x: (-x[0], x[1])):
        if cancer in cancer_types:
            continue
        files = list(path.parent.glob('bulk-*.ndjson'))
        if len(files) != 1:
            raise ValueError(f'Expected one FHIR export in {path.parent}')
        selected.append((info, files[0]))
        cancer_types.add(cancer)
        if len(selected) == limit:
            break
    if not selected:
        raise ValueError('No GDC studies with observed CarePlans')
    return selected


def patient_split(patient):
    bucket = int(hashlib.sha256(('careplan-v1/' + patient).encode()).hexdigest()[:8], 16) % 100
    return 'train' if bucket < 60 else 'validation' if bucket < 80 else 'test'
