"""Prespecified exploratory equivalence and study-process rewards."""

import math


def equivalence_test(a, na, b, nb, margin=0.10, alpha=0.05):
    if not 0 < margin < 1 or not 0 < alpha < 0.5:
        raise ValueError('Invalid prespecified margin/alpha')
    if any(type(x) is not int for x in (a, na, b, nb)) or not (0 <= a <= na and 0 <= b <= nb):
        raise ValueError('Invalid binary counts')
    base = {
        'method': 'Agresti-Caffo two one-sided tests',
        'margin': margin,
        'alpha': alpha,
        'scope': 'synthetic exploratory comparison',
    }
    if min(na, nb) < 2:
        return {**base, 'verdict': 'insufficient_data', 'pvalue': None}
    pa, pb = (a + 1) / (na + 2), (b + 1) / (nb + 2)
    diff = pa - pb
    se = math.sqrt(pa * (1 - pa) / (na + 2) + pb * (1 - pb) / (nb + 2))
    lower = 0.5 * math.erfc((diff + margin) / se / math.sqrt(2))
    upper = 0.5 * math.erfc((margin - diff) / se / math.sqrt(2))
    p = max(lower, upper)
    return {
        **base,
        'pvalue': p,
        'p_lower': lower,
        'p_upper': upper,
        'adjusted_difference': diff,
        'verdict': 'equivalent_within_margin' if p < alpha else 'equivalence_not_established',
    }


def design_credit(studies):
    """No credit for significance; only registered, executed, independent comparisons."""
    valid = []
    for s in studies:
        x = s.get('sqlite_execution', {})
        spec = x.get('execution_spec', {})
        valid.append(
            bool(
                x.get('executed_at')
                and x.get('protocol_hash')
                and x.get('record_hash')
                and x.get('analysis_unit') == 'patient'
                and type(spec.get('followup_days')) is int
                and spec['followup_days'] > 0
                and spec.get('outcome') in {'response_observed', 'toxicity_observed'}
                and x.get('matched_n', 0) >= 2
                and x.get('comparator_n', 0) >= 2
            )
        )
    return 0.2 if valid and all(valid) else -0.2


def expected_interpretation(study):
    from .study_conclusion import study_conclusion

    return study_conclusion(study)
