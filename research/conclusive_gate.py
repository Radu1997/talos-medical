"""Fail-closed study support required for clinical care-plan output."""

from copy import deepcopy
from .study_conclusion import study_conclusion, is_conclusive
from .exploratory_decision import verified_decision
from onkorag.training.field_scores import atomic_claims


def gate_fields(fields, studies, *, sources=(), facts=None):
    result = deepcopy(fields)
    eligible = {}
    blocked = []
    exploratory = {}
    from .study_treatment import compile_treatment

    compiled, treatment_audit = compile_treatment(studies, sources, facts or {})
    result.update(compiled)
    for study in studies:
        execution = study.get('sqlite_execution', {})
        verdict = study_conclusion(study)
        if not is_conclusive(study):
            decision = verified_decision(study)
            if decision is None:
                continue
            verdict = 'exploratory'
            exploratory['study:' + execution.get('execution_id', '')] = decision
        if execution.get('execution_id') and execution.get('evidence_passage'):
            eligible['study:' + execution['execution_id']] = (execution, verdict)
    for path, row in list(result.items()):
        if (
            path == '_decision_objects'
            or path.startswith('CarePlan.activity')
            or path == 'CarePlan.contained'
        ):
            result.pop(path, None)
            continue
        if not path.startswith('therapy.'):
            continue
        if path in compiled:
            if not row.get('value'):
                blocked.append(path)
            continue
        claims = atomic_claims(str(row.get('value') or ''))
        supported = set()
        ids = set()
        if row.get('verification') == 'accepted_evidence':
            for citation in row.get('citations', []):
                match = eligible.get(citation.get('id'))
                if not match:
                    continue
                execution, verdict = match
                if verdict == 'exploratory' and path != 'therapy.evidence':
                    continue
                # A biomarker association is not a drug/regimen/dose recommendation.
                if execution.get('execution_spec', {}).get(
                    'exposure'
                ) != 'treatment_exposed' and path not in {'therapy.evidence', 'therapy.rationale'}:
                    continue
                # Equivalence supports a comparative finding, not a prescription or dose.
                if verdict == 'equivalent_within_margin' and path not in {
                    'therapy.evidence',
                    'therapy.rationale',
                }:
                    continue
                quote = citation.get('exact_passage')
                if quote and quote in execution['evidence_passage'] and citation.get('claim') in claims:
                    supported.add(citation['claim'])
                    ids.add(citation['id'])
        if claims and all(claim in supported for claim in claims):
            row['conclusive_study_ids'] = sorted(ids - set(exploratory))
            if ids & set(exploratory):
                row['exploratory_study_ids'] = sorted(ids & set(exploratory))
                row['evidence_level'] = 'exploratory_synthetic_comparison'
                row['uncertainty'] = [exploratory[sid] for sid in row['exploratory_study_ids']]
            continue
        reason = 'No conclusive executed study supports every claim in this field; literature and peer plans alone cannot unlock it.'
        result[path] = {
            'value': None,
            'verification': 'blocked_conclusive_study',
            'missing_reason': reason,
            'citations': [],
        }
        blocked.append(path)
    return result, {
        'policy': 'conclusive-or-explicit-exploratory-evidence-v2',
        'conclusive_study_ids': sorted(set(eligible) - set(exploratory)),
        'exploratory_study_ids': sorted(exploratory),
        'treatment_compilation': treatment_audit,
        'blocked_fields': blocked,
        'status': 'blocked' if blocked else 'passed',
    }
