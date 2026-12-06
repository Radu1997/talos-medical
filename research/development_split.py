"""Fixed lineage-disjoint development set carved only from training donors."""

import hashlib
from collections import defaultdict


def split_development(records):
    families = defaultdict(set)
    for r in records:
        families[r['family']].add(r['donor_id'])
    selected = set()
    for family, donors in sorted(families.items()):
        ordered = sorted(donors, key=lambda d: hashlib.sha256(('dev-v1:' + str(d)).encode()).hexdigest())
        if len(ordered) > 1:
            selected.update(ordered[: max(1, round(len(ordered) * 0.2))])
    train = [r for r in records if r['donor_id'] not in selected]
    dev = [r for r in records if r['donor_id'] in selected]
    if not train or not dev:
        raise ValueError('Insufficient independent donors for development split')
    return train, dev


def split_calibration(records, fraction=0.2):
    """Fixed donor-disjoint calibration subset, stratified by family."""
    if not 0 < fraction < 1:
        raise ValueError('Invalid calibration fraction')
    groups = defaultdict(set)
    for row in records:
        groups[row['family']].add(row['donor_id'])
    chosen = set()
    for family, donors in sorted(groups.items()):
        ordered = sorted(donors, key=lambda d: hashlib.sha256(('cal-v1:' + str(d)).encode()).hexdigest())
        if len(ordered) > 2:
            chosen.update(ordered[: max(1, round(len(ordered) * fraction))])
    remaining = [r for r in records if r['donor_id'] not in chosen]
    calibration = [r for r in records if r['donor_id'] in chosen]
    if not remaining or not calibration:
        raise ValueError('Insufficient donors for calibration')
    return remaining, calibration
