"""Medication exposure inventory: recorded events only, no PK inference."""
from copy import deepcopy

MEDICATION_TYPES = {'MedicationRequest', 'MedicationAdministration', 'MedicationStatement'}
RECORD_KIND = {
    'MedicationRequest': 'order',
    'MedicationAdministration': 'administration',
    'MedicationStatement': 'reported_use',
}


def _contained_medications(resource):
    """Map #id -> list of contained resources for contained Medication resources only."""
    contained = resource.get('contained') or []
    if not isinstance(contained, list):
        contained = []
    by_id = {}
    for item in contained:
        if not isinstance(item, dict):
            continue
        cid = item.get('id')
        if not isinstance(cid, str) or not cid:
            continue
        key = '#' + cid
        by_id.setdefault(key, []).append(item)
    return by_id


def _bundle_medication_index(entries):
    """Map fullUrl and ResourceType/id -> list of resources (deduped per resource)."""
    by_ref = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        r = entry.get('resource')
        if not isinstance(r, dict):
            continue
        full_url = entry.get('fullUrl')
        rid = r.get('id')
        rtype = r.get('resourceType')
        keys = set()
        if isinstance(full_url, str) and full_url:
            keys.add(full_url)
        if isinstance(rid, str) and rid and isinstance(rtype, str) and rtype:
            keys.add(rtype + '/' + rid)
        for key in keys:
            by_ref.setdefault(key, []).append(r)
    return by_ref


def _resolve(reference, contained_index, bundle_index):
    """Return (medication_or_None, identity_status)."""
    if not isinstance(reference, str) or not reference:
        return None, 'missing'
    if reference.startswith('#'):
        candidates = contained_index.get(reference, [])
        if not candidates:
            return None, 'missing'
        if len(candidates) > 1:
            return None, 'ambiguous'
        if candidates[0].get('resourceType') != 'Medication':
            return None, 'wrong_resource_type'
        return candidates[0], 'resolved'
    candidates = bundle_index.get(reference, [])
    if not candidates:
        return None, 'missing'
    if len(candidates) > 1:
        return None, 'ambiguous'
    if candidates[0].get('resourceType') != 'Medication':
        return None, 'wrong_resource_type'
    return candidates[0], 'resolved'


def _valid_concept(value):
    """Return True only for a non-empty dict codeable concept."""
    if not isinstance(value, dict):
        return False
    if not value:
        return False
    return True


def _period_start(value):
    """Return start of a period dict, or None if malformed."""
    if not isinstance(value, dict):
        return None
    return value.get('start')


def medication_trace(bundle):
    entries = bundle.get('entry', []) if isinstance(bundle, dict) else []
    if not isinstance(entries, list):
        entries = []
    bundle_index = _bundle_medication_index(entries)
    records = []
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        r = entry.get('resource')
        if not isinstance(r, dict):
            continue
        typ = r.get('resourceType')
        if typ not in MEDICATION_TYPES or r.get('status') == 'entered-in-error':
            continue
        med = r.get('medicationCodeableConcept')
        med_ref = r.get('medicationReference')
        ref = med_ref.get('reference') if isinstance(med_ref, dict) else None
        identity_status = 'missing'
        if _valid_concept(med):
            identity_status = 'resolved'
        elif isinstance(ref, str) and ref:
            contained_index = _contained_medications(r)
            resolved, identity_status = _resolve(ref, contained_index, bundle_index)
            if resolved is not None:
                med = resolved.get('code')
                if not _valid_concept(med):
                    identity_status = 'missing'
                    med = None
        else:
            med = None
        time_value = r.get('authoredOn') or r.get('effectiveDateTime')
        if not time_value:
            time_value = _period_start(r.get('effectivePeriod'))
        records.append({
            'bundle_path': f'entry[{i}].resource',
            'resource_type': typ,
            'record_kind': RECORD_KIND[typ],
            'status': r.get('status'),
            'intent': r.get('intent'),
            'medication': deepcopy(med),
            'medication_reference': ref,
            'identity_status': identity_status,
            'time': time_value,
            'dosage': deepcopy(r.get('dosageInstruction') if typ == 'MedicationRequest' else r.get('dosage')),
        })
    return {
        'records': records,
        'exposure_calculated': False,
        'note': 'Recorded orders, administrations and reported use are distinct; timestamps and doses require validation before PK modelling.',
    }
