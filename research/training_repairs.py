"""Bounded study context, conservative interpretation parsing and auditable rewards."""

import re


def study_summary(study):
    x = study.get('sqlite_execution', {})
    reg = study.get('protocol', {}).get('benchmark_registration', {})
    return {
        'execution_id': x.get('execution_id'),
        'executed_at': x.get('executed_at'),
        'arms': reg.get('arms', {}),
        'endpoint': reg.get('endpoint_label', x.get('endpoint')),
        'counts': {
            k: x.get(k) for k in ('matched_successes', 'matched_n', 'comparator_successes', 'comparator_n')
        },
        'interval': x.get('rate_difference_interval'),
        'equivalence': {k: x.get('equivalence', {}).get(k) for k in ('verdict', 'margin', 'alpha', 'pvalue')},
        'verdict': study.get('association_verdict'),
        'exploratory_preference': x.get('exploratory_decision', {}).get('decision'),
        'scope': 'Synthetic comparison; not individual efficacy, eligibility or dose evidence.',
    }


def interpretation(answer, expected, study=None):
    text = answer.strip().lower().strip('` .')
    options = {'supports_association', 'contradicts_association', 'inconclusive', 'equivalent_within_margin'}
    if text in options:
        return {
            'normalized': text,
            'faithful': text == expected,
            'reasoning_verified': False,
            'reason': 'explicit_label_only',
        }
    if text.startswith('unresolved'):
        return {'normalized': None, 'faithful': False, 'reason': 'technical_or_unresolved'}
    # Accept a cautious paraphrase, never a contradiction hidden after the label.
    if re.search(
        r'equivalence interval (?:crosses|includes) zero|(?:because|since).{0,100}(?:crosses|includes|contains) zero.{0,100}equivalence|(?:crosses|includes|contains) zero,? so.{0,70}equivalence',
        text,
    ):
        return {
            'normalized': None,
            'faithful': False,
            'reasoning_verified': False,
            'reason': 'difference_interval_does_not_test_equivalence',
        }
    if study is not None:
        eq = study.get('sqlite_execution', {}).get('equivalence', {})
        for match in re.finditer(r'\bp\s*=\s*(0?\.\d+)(?:\s*([<>])\s*(0?\.\d+))?', text):
            p = float(match[1])
            actual = eq.get('pvalue')
            if (
                actual is None
                or abs(p - actual) > 0.001
                or (match[3] and abs(float(match[3]) - eq.get('alpha', -1)) > 0.0001)
            ):
                return {
                    'normalized': None,
                    'faithful': False,
                    'reasoning_verified': False,
                    'reason': 'statistical_number_mismatch',
                }
        if re.search(r'(?:difference )?interval (?:crosses|includes|contains) zero', text):
            interval = study.get('sqlite_execution', {}).get('rate_difference_interval')
            if not interval or not interval[0] <= 0 <= interval[1]:
                return {
                    'normalized': None,
                    'faithful': False,
                    'reasoning_verified': False,
                    'reason': 'interval_claim_mismatch',
                }
    clauses = re.split(r'(?<!\d)[.;](?!\d)|\bbut\b|\bhowever\b', text)
    positive = []
    for clause in clauses:
        if re.search(r'\b(?:no|not|neither|cannot|doesn.t|does not|fails|failed|insufficient)\b', clause):
            continue
        if re.search(
            r'significant|equivalent|equivalence|superior|effective|supports.association|contradicts.association',
            clause,
        ):
            positive.append(clause)
    if (
        expected == 'inconclusive'
        and re.search(r'\binconclusive\b|insufficient evidence|no clear (?:preference|association)', text)
        and not positive
    ):
        return {
            'normalized': 'inconclusive',
            'faithful': True,
            'reasoning_verified': bool(study and re.search(r'interval|test fails|test failed|p\s*=', text)),
            'reason': 'checked_cautious_paraphrase',
        }
    return {'normalized': None, 'faithful': False, 'reason': 'ambiguous_or_overclaim'}


def normalized_reward(coverage, incompatible, traces, interpretations, studies):
    from .study_reward import design_credit

    n = max(1, len(traces))
    bad = (
        sum(t.get('status') in {'rejected_question', 'fact_conflict', 'unsupported_answer'} for t in traces)
        / n
    )
    fidelity = sum(
        c.get('faithful', False) and c.get('reasoning_verified', False) for c in interpretations
    ) / max(1, len(interpretations))
    parts = {
        'coverage': 0.35 * coverage * fidelity,
        'faithful_interpretation': 0.45 * fidelity,
        'valid_design': max(0.0, design_credit(studies)) * 0.5 if studies else 0.0,
        'failed_attempt_fraction': -0.2 * bad,
        'bounded_cost': -0.05 * min(1.0, n / 12),
        'incompatible_penalty': -min(1.0, float(incompatible)),
    }
    return max(-1.0, min(1.0, sum(parts.values()))), parts
