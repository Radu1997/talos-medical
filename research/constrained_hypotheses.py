"""Prespecify feasible descriptive questions without inspecting outcome magnitudes."""
from collections import Counter
from datetime import datetime
import hashlib
import json


def feasible_designs(rows, min_cell_size):
    counts = Counter(r.get('patient_key') for r in rows)
    candidates = []
    for exposure in ('biomarker_match', 'treatment_exposed'):
        for endpoint in ('response_observed', 'toxicity_observed'):
            horizons = {}
            for row in rows:
                if not row.get('patient_key') or counts[row['patient_key']] != 1:
                    continue
                if row.get(exposure) not in (0, 1) or row.get(endpoint) not in (0, 1):
                    continue
                if not row.get('endpoint_source') or row.get('observation_provenance') not in ('observed', 'synthetic_observation'):
                    continue
                try:
                    start = datetime.fromisoformat(row['index_date'].replace('Z', '+00:00'))
                    end = datetime.fromisoformat(row['endpoint_date'].replace('Z', '+00:00'))
                    days = (end - start).days
                except (KeyError, ValueError, TypeError):
                    continue
                if days <= 0:
                    continue
                arms = horizons.setdefault(days, [0, 0])
                arms[int(row[exposure])] += 1
            for days, arms in sorted(horizons.items()):
                if min(arms) < min_cell_size:
                    continue
                candidates.append({'id': f'{exposure}:{endpoint}:{days}', 'exposure': exposure,
                    'outcome': endpoint, 'followup_days': days, 'arm_counts': arms,
                    'analysis': 'descriptive_binary', 'direction': 'higher'})
    # Availability only: never select by response rates, effect sizes or significance.
    return sorted(candidates, key=lambda d: (-min(d['arm_counts']), d['id']))


def formulate(llm, candidates, field, biomarkers):
    if not candidates:
        return [], {'status': 'blocked', 'reason': 'No dated, independent comparison with sufficient measured endpoints in both arms.'}
    response = llm.complete_text(
        'Select one registered descriptive study ID from options. Return only its exact ID. '
        'These are availability-checked associations, not treatment efficacy questions. Do not invent variables.',
        '### TASK\n' + json.dumps({'request_stage': 'hypothesis', 'field': field,
            'question': 'Which available comparison should be investigated?', 'options': candidates,
            'biomarkers': biomarkers}))
    choice = next((c for c in candidates if c['id'] == response.strip()), None)
    audit = {'model_answer': response, 'allowed_ids': [c['id'] for c in candidates],
             'origin': 'llm_selected_registered_design' if choice else 'prespecified_availability_fallback'}
    if choice is None:
        choice = candidates[0]
        audit['rejection_reason'] = 'Model did not return a registered ID; used the largest minimum arm count, without inspecting outcome values.'
    exposure = choice['exposure']
    endpoint = choice['outcome']
    days = choice['followup_days']
    label = ('at least one shared measured biomarker value matching the index patient' if exposure == 'biomarker_match'
             else 'the explicitly recorded treatment exposure')
    question = f'Among independent same-tumour baseline patients, is {endpoint} at {days} days more frequent with {label} than without it?'
    identity = 'registered-' + hashlib.sha256((choice['id'] + json.dumps(biomarkers, sort_keys=True)).encode()).hexdigest()[:12]
    design = {**choice, 'hypothesis_id': identity, 'contract': 'availability-registered-v1'}
    return [{'id': identity, 'field': field, 'question': question,
        'hypothesis': f'{endpoint} is more frequent in {exposure}=1 than {exposure}=0 at {days} days.',
        'exposure': exposure, 'comparator': exposure + '=0', 'outcome': endpoint,
        'rationale': 'Exploratory descriptive association using recorded endpoints. Direction prespecified as higher before examining outcomes. Not a drug efficacy or eligibility test.',
        'citations': [], 'researchable': True, 'registered_design': design}], audit
