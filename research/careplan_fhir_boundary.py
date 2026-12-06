"""Strict FHIR JSON boundary for model-derived CarePlan field values."""
from copy import deepcopy

ALLOWED_STATUS = {'draft', 'active', 'on-hold', 'revoked', 'completed', 'entered-in-error', 'unknown'}
ALLOWED_INTENT = {'proposal', 'plan', 'order', 'option', 'directive'}
SCALARS = {'id', 'language', 'title', 'description', 'created'}
OBJECTS = {'meta', 'subject', 'encounter', 'period', 'author'}
ARRAYS = {'identifier', 'instantiatesCanonical', 'instantiatesUri', 'category', 'addresses', 'supportingInfo', 'goal'}


def careplan_from_fields(fields: dict, bundle: dict) -> dict:
    patients = [e.get('resource', {}) for e in bundle.get('entry', [])
                if e.get('resource', {}).get('resourceType') == 'Patient' and e['resource'].get('id')]
    if len(patients) != 1:
        raise ValueError('CarePlan requires exactly one Patient reference')
    plan = {'resourceType': 'CarePlan', 'status': 'draft', 'intent': 'proposal',
            'title': 'Synthetic longitudinal research care plan',
            'subject': {'reference': 'Patient/'+patients[0]['id']}}
    for path, row in fields.items():
        if not path.startswith('CarePlan.') or row.get('value') is None:
            continue
        name, value = path.removeprefix('CarePlan.'), deepcopy(row['value'])
        if name in SCALARS and isinstance(value, str):
            plan[name] = value
        elif name in OBJECTS and isinstance(value, dict):
            plan[name] = value
        elif name in ARRAYS and isinstance(value, list):
            plan[name] = value
        elif name in {'status', 'intent'}:
            if value not in (ALLOWED_STATUS if name == 'status' else ALLOWED_INTENT):
                raise ValueError('Invalid CarePlan '+name)
            plan[name] = value
        elif name == 'contained':
            if not isinstance(value, list) or any(not isinstance(r, dict) or not r.get('resourceType') or not r.get('id') for r in value):
                raise ValueError('Contained resources require resourceType and id')
            plan['contained'] = value
        elif name in {'activity', 'activity[extended]', 'activity[extended/Therapieempfehlung]'}:
            if not isinstance(value, list):
                raise ValueError('CarePlan.activity must be a list')
            plan['activity'] = value
        elif name == 'note':
            if not isinstance(value, list) or any(not isinstance(n, dict) or not isinstance(n.get('text'), str) for n in value):
                raise ValueError('CarePlan.note requires text objects')
            plan['note'] = value
    contained_ids = [r['id'] for r in plan.get('contained', [])]
    if len(contained_ids) != len(set(contained_ids)):
        raise ValueError('Duplicate contained resource IDs')
    for activity in plan.get('activity', []):
        reference = activity.get('reference', {}).get('reference') if isinstance(activity, dict) else None
        if not reference or not reference.startswith('#') or reference[1:] not in contained_ids:
            raise ValueError('Every CarePlan activity must resolve to a contained resource')
    plan['status'] = 'draft'
    plan['intent'] = 'proposal'
    plan.setdefault('note', []).append({'text': 'Synthetic research proposal only; clinician review required.'})
    return plan
