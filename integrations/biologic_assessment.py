'''Integration: combine pathway, toxicity and selectivity into a review decision.'''
import math


def _check_finite_unit(value, name):
    if isinstance(value, bool) or not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(name + ' must be a finite float in [0, 1]')
    return float(value)


def _check_pathway(value):
    if isinstance(value, bool) or not math.isfinite(value) or value < 0.0:
        raise ValueError('pathway must be a finite non-negative float')
    return float(value)


def _check_selectivity(value):
    if isinstance(value, bool) or not math.isfinite(value) or value <= 0.0:
        raise ValueError('selectivity_ratio must be a finite positive float')
    return float(value)


def _safety_band(value):
    if value >= 0.6:
        return 'high'
    if value >= 0.3:
        return 'moderate'
    return 'low'


def assess(occupancy, pathway, toxicity, selectivity_ratio):
    occupancy = _check_finite_unit(occupancy, 'occupancy')
    pathway = _check_pathway(pathway)
    if not isinstance(toxicity, dict):
        raise ValueError('toxicity must be a dict')
    for key in ('herg', 'dili', 'ames'):
        if key not in toxicity:
            raise ValueError('missing toxicity key: ' + key)
    herg = _check_finite_unit(toxicity['herg'], 'toxicity.herg')
    dili = _check_finite_unit(toxicity['dili'], 'toxicity.dili')
    ames = _check_finite_unit(toxicity['ames'], 'toxicity.ames')
    selectivity_ratio = _check_selectivity(selectivity_ratio)
    safety = max(herg, dili, ames)
    safety_veto = safety >= 0.6
    selectivity_veto = selectivity_ratio < 10.0
    efficacy = pathway >= 0.3
    reasons = []
    if safety_veto:
        reasons.append('safety:' + _safety_band(safety))
    if selectivity_veto:
        reasons.append('selectivity:<10x')
    if not efficacy:
        reasons.append('pathway_low')
    decision = (
        'hold_safety'
        if safety_veto
        else 'hold_selectivity'
        if selectivity_veto
        else 'review'
        if efficacy
        else 'insufficient_effect'
    )
    return {
        'decision': decision,
        'efficacy': efficacy,
        'safety_max': safety,
        'selectivity_ratio': selectivity_ratio,
        'reasons': sorted(reasons),
        'scope': 'research_only; vetoes are declared thresholds',
    }
