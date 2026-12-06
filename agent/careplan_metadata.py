"""Administrative output assembly; these fields are not clinical inference tasks."""

import hashlib, json
from onkorag.fhir.mtb_careplan_contract import CAREPLAN_FIELDS, PROFILE_URL

CLINICAL_ROOTS = {'text', 'description', 'goal', 'activity', 'note', 'supportingInfo'}
ADMIN_PATHS = {f'CarePlan.{name}' for name in CAREPLAN_FIELDS if name not in CLINICAL_ROOTS}


def administrative_fields(bundle, *, language='de'):
    if language not in {'de', 'en'}:
        raise ValueError('Unsupported configured output language')
    resources = [e.get('resource', {}) for e in bundle.get('entry', [])]
    patients = [r for r in resources if r.get('resourceType') == 'Patient' and r.get('id')]
    values = {
        'id': 'plan-' + hashlib.sha256(json.dumps(bundle, sort_keys=True).encode()).hexdigest()[:24],
        'meta': {'profile': [PROFILE_URL]},
        'language': language,
        'status': 'draft',
        'intent': 'proposal',
        'title': 'MTB-Therapieplan' if language == 'de' else 'MTB care plan',
        'subject': {'reference': 'Patient/' + patients[0]['id']} if len(patients) == 1 else None,
        'addresses': [
            {'reference': 'Condition/' + r['id']}
            for r in resources
            if r.get('resourceType') == 'Condition' and r.get('id')
        ]
        or None,
    }
    result = {}
    for path in ADMIN_PATHS:
        key = path.split('.', 1)[1]
        value = values.get(key)
        reason = 'No explicit administrative metadata supplied; not inferred from clinical findings.'
        if key == 'contained':
            reason = 'Assembled from generated clinical resources at output serialization.'
        result[path] = {
            'value': value,
            'citations': [],
            'rationale': 'Deterministic output configuration or input resource reference.',
            'missing_reason': reason if value is None else None,
            'next_question': None,
            'resolution': 'administrative',
            'missing_eligibility_criteria': [],
        }
    return result
