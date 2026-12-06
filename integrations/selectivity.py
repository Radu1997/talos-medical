'''Selectivity: off-target panel margins and classification.'''
import math


def _is_valid_number(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and value > 0


def _is_clean_name(name):
    if not isinstance(name, str):
        return False
    stripped = name.strip()
    if stripped == '':
        return False
    return name == stripped


def _ratio_key(margin):
    return margin['ratio']


def selectivity_index(target_ic50_M, off_targets):
    if not _is_valid_number(target_ic50_M):
        raise ValueError('target_ic50_M must be finite positive')
    if not isinstance(off_targets, list) or len(off_targets) == 0:
        raise ValueError('off_targets must be a non-empty list')
    margins = []
    for off_target in off_targets:
        if not isinstance(off_target, dict):
            raise ValueError('each off_target must be a dict')
        name = off_target.get('name')
        ic50 = off_target.get('ic50_M')
        if not _is_clean_name(name):
            raise ValueError('name must be a clean non-empty string')
        if not _is_valid_number(ic50):
            raise ValueError('ic50_M must be finite positive')
        ratio = ic50 / target_ic50_M
        if not _is_valid_number(ratio):
            raise ValueError('ratio must be finite positive')
        margins.append({'name': name, 'ratio': ratio})
    sorted_margins = sorted(margins, key=_ratio_key)
    min_ratio = sorted_margins[0]['ratio']
    closest = sorted_margins[0]['name']
    return {
        'index': min_ratio,
        'closest': closest,
        'margins': sorted_margins,
        'method': 'min_off_target_ratio'
    }


def classify_margin(ratio):
    if not _is_valid_number(ratio):
        raise ValueError('ratio must be finite positive')
    if ratio >= 100:
        return 'selective'
    if ratio >= 10:
        return 'marginal'
    return 'nonselective'


def pan_summary(margins):
    if not isinstance(margins, list) or len(margins) == 0:
        raise ValueError('margins must be a non-empty list')
    counts = {
        'selective': 0,
        'marginal': 0,
        'nonselective': 0
    }
    for margin in margins:
        if not isinstance(margin, dict):
            raise ValueError('each margin must be a dict')
        ratio = margin.get('ratio')
        if not _is_valid_number(ratio):
            raise ValueError('ratio must be finite positive')
        classification = classify_margin(ratio)
        counts[classification] += 1
    return {
        'selective': counts['selective'],
        'marginal': counts['marginal'],
        'nonselective': counts['nonselective'],
        'total': len(margins),
        'method': 'declared_thresholds'
    }