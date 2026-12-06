"""One executed-study conclusion contract shared by drafting and output gating."""

from .study_design_contract import association_verdict
from .study_reward import equivalence_test


def study_conclusion(study):
    x = study.get('sqlite_execution', {})
    if not x.get('executed_at') or not x.get('citable'):
        return 'inconclusive'
    protocol = study.get('protocol', {})
    registration = protocol.get('benchmark_registration', {})
    eq = protocol.get('equivalence', {})
    margin = registration.get('equivalence_margin', eq.get('margin'))
    alpha = registration.get('alpha_per_test', eq.get('alpha', 0.05))
    if (
        margin is not None
        and x.get('analysis_unit') == 'patient'
        and x.get('protocol_hash')
        and x.get('record_hash')
    ):
        try:
            result = equivalence_test(
                x.get('matched_successes'),
                x.get('matched_n'),
                x.get('comparator_successes'),
                x.get('comparator_n'),
                margin,
                alpha,
            )
            if result['verdict'] == 'equivalent_within_margin':
                return result['verdict']
        except (TypeError, ValueError):
            pass
    return association_verdict(x, study.get('tested_direction'))


def is_conclusive(study):
    return study_conclusion(study) in {
        'supports_association',
        'contradicts_association',
        'equivalent_within_margin',
    }
