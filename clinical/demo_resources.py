"""Build and validate observations used to enrich demonstration bundles."""
from copy import deepcopy


LOINC_SYSTEM = 'http://loinc.org'
BP_PANEL_CODE = '85354-9'
BP_SYSTOLIC = '8480-6'
BP_DIASTOLIC = '8462-4'
UCUM_SYSTEM = 'http://unitsofmeasure.org'
ABSENT_SYSTEM = 'http://terminology.hl7.org/CodeSystem/data-absent-reason'
CATEGORY_SYSTEM = 'http://terminology.hl7.org/CodeSystem/observation-category'


def require_nonempty_string(value, name):
    if not isinstance(value, str):
        raise ValueError(name + ' must be a nonempty string')
    if value.strip() == '':
        raise ValueError(name + ' must be a nonempty string')
    return value


def is_number(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return True
    return False


def check_finite(value):
    if value != value:
        raise ValueError('value must be finite')
    if value > 1.7976931348623157e308:
        raise ValueError('value must be finite')
    if value < -1.7976931348623157e308:
        raise ValueError('value must be finite')
    return value


def build_quantity(value, unit, unit_code):
    check_finite(value)
    quantity = {'value': value}
    if isinstance(unit, str):
        quantity['unit'] = unit
    quantity['system'] = UCUM_SYSTEM
    if isinstance(unit_code, str):
        quantity['code'] = unit_code
    return quantity


def build_meta(source):
    return {
        'source': source,
        'tag': [
            {
                'system': 'urn:talos:provenance',
                'code': 'synthetic-demo',
            }
        ],
    }


def build_category(category):
    return [
        {
            'coding': [
                {
                    'system': CATEGORY_SYSTEM,
                    'code': category,
                }
            ]
        }
    ]


def normalize_category(obs):
    category = obs.get('category')
    if category is None:
        return 'laboratory'
    if category != 'laboratory' and category != 'vital-signs':
        return 'laboratory'
    return category


def enrich_bundle(bundle, observations):
    result = deepcopy(bundle)
    entries = result.get('entry')
    if entries is None:
        entries = []
        result['entry'] = entries

    patient_entries = []
    for entry in entries:
        resource = entry.get('resource')
        if isinstance(resource, dict) and resource.get('resourceType') == 'Patient':
            patient_entries.append(entry)
    if len(patient_entries) != 1:
        raise ValueError('bundle must contain exactly one Patient resource')

    patient_entry = patient_entries[0]
    patient_resource = patient_entry.get('resource')
    patient_full_url = patient_entry.get('fullUrl')
    if isinstance(patient_full_url, str) and patient_full_url.strip() != '':
        subject_reference = patient_full_url
    else:
        patient_id = patient_resource.get('id')
        if not isinstance(patient_id, str) or patient_id.strip() == '':
            raise ValueError('Patient.id must be a nonempty string when fullUrl is absent')
        subject_reference = 'Patient/' + patient_id

    existing_ids = []
    existing_codes = []
    existing_bp_groups = []
    for entry in entries:
        resource = entry.get('resource')
        if not isinstance(resource, dict):
            continue
        if resource.get('resourceType') != 'Observation':
            continue
        rid = resource.get('id')
        if isinstance(rid, str):
            existing_ids.append(rid)
        code = resource.get('code')
        if isinstance(code, dict):
            codings = code.get('coding')
            if isinstance(codings, list):
                for coding in codings:
                    if isinstance(coding, dict):
                        existing_codes.append((coding.get('system'), coding.get('code')))
        components = resource.get('component')
        if isinstance(components, list):
            for component in components:
                if not isinstance(component, dict):
                    continue
                ccode = component.get('code')
                if isinstance(ccode, dict):
                    ccodings = ccode.get('coding')
                    if isinstance(ccodings, list):
                        for coding in ccodings:
                            if isinstance(coding, dict):
                                existing_codes.append((coding.get('system'), coding.get('code')))
        if isinstance(code, dict):
            codings = code.get('coding')
            if isinstance(codings, list):
                for coding in codings:
                    if isinstance(coding, dict):
                        if coding.get('system') == LOINC_SYSTEM and coding.get('code') == BP_PANEL_CODE:
                            meta = resource.get('meta')
                            src = None
                            if isinstance(meta, dict):
                                src = meta.get('source')
                            existing_bp_groups.append((resource.get('effectiveDateTime'), src))

    bp_groups = []
    bp_group_keys = []
    for obs in observations:
        obs_id = require_nonempty_string(obs.get('id'), 'id')
        system = require_nonempty_string(obs.get('system'), 'system')
        code = require_nonempty_string(obs.get('code'), 'code')
        date = require_nonempty_string(obs.get('date'), 'date')
        source = require_nonempty_string(obs.get('source'), 'source')
        if system == LOINC_SYSTEM and (code == BP_SYSTOLIC or code == BP_DIASTOLIC):
            key = (date, source)
            found = False
            for existing_key in bp_group_keys:
                if existing_key == key:
                    found = True
            if not found:
                bp_group_keys.append(key)
                bp_groups.append({'key': key, 'items': []})
            for group in bp_groups:
                if group.get('key') == key:
                    group.get('items').append(obs)

    processed_bp_keys = []
    for group in bp_groups:
        key = group.get('key')
        items = group.get('items')
        date = key[0]
        source = key[1]

        skip = False
        for existing_key in existing_bp_groups:
            if existing_key == key:
                skip = True
        if skip:
            continue

        systolic = None
        diastolic = None
        for item in items:
            item_code = item.get('code')
            if item_code == BP_SYSTOLIC and systolic is None:
                systolic = item
            if item_code == BP_DIASTOLIC and diastolic is None:
                diastolic = item

        if systolic is None and diastolic is None:
            continue

        panel_source = None
        if systolic is not None:
            panel_source = systolic
        else:
            panel_source = diastolic

        panel_id = require_nonempty_string(panel_source.get('id'), 'id')
        category = normalize_category(panel_source)

        components = []
        for item in items:
            item_code = item.get('code')
            if item_code != BP_SYSTOLIC and item_code != BP_DIASTOLIC:
                continue
            value = item.get('value')
            if isinstance(value, str):
                raise ValueError('blood pressure component value must be numeric')
            if isinstance(value, bool):
                raise ValueError('blood pressure component value must be numeric')
            component = {
                'code': {
                    'coding': [
                        {
                            'system': LOINC_SYSTEM,
                            'code': item_code,
                        }
                    ]
                }
            }
            if is_number(value):
                component['valueQuantity'] = build_quantity(value, item.get('unit'), item.get('unit_code'))
            elif value is None:
                component['dataAbsentReason'] = {
                    'coding': [
                        {
                            'system': ABSENT_SYSTEM,
                            'code': 'unknown',
                        }
                    ]
                }
            else:
                raise ValueError('blood pressure component value must be numeric')
            components.append(component)

        present_codes = []
        for component in components:
            codings = component.get('code').get('coding')
            for coding in codings:
                present_codes.append(coding.get('code'))
        for needed in (BP_SYSTOLIC, BP_DIASTOLIC):
            found = False
            for present in present_codes:
                if present == needed:
                    found = True
            if not found:
                components.append(
                    {
                        'code': {
                            'coding': [
                                {
                                    'system': LOINC_SYSTEM,
                                    'code': needed,
                                }
                            ]
                        },
                        'dataAbsentReason': {
                            'coding': [
                                {
                                    'system': ABSENT_SYSTEM,
                                    'code': 'unknown',
                                }
                            ]
                        },
                    }
                )

        resource = {}
        resource['resourceType'] = 'Observation'
        resource['id'] = panel_id
        resource['status'] = 'final'
        resource['category'] = build_category(category)
        resource['code'] = {
            'coding': [
                {
                    'system': LOINC_SYSTEM,
                    'code': BP_PANEL_CODE,
                    'display': 'Blood pressure',
                }
            ],
            'text': 'Blood pressure',
        }
        resource['subject'] = {'reference': subject_reference}
        resource['effectiveDateTime'] = date
        resource['component'] = components
        resource['meta'] = build_meta(source)

        new_entry = {
            'fullUrl': 'urn:talos:demo-observation:' + panel_id,
            'resource': resource,
        }
        entries.append(new_entry)
        existing_ids.append(panel_id)
        existing_codes.append((LOINC_SYSTEM, BP_PANEL_CODE))
        existing_bp_groups.append(key)
        processed_bp_keys.append(key)

    for obs in observations:
        obs_id = require_nonempty_string(obs.get('id'), 'id')
        system = require_nonempty_string(obs.get('system'), 'system')
        code = require_nonempty_string(obs.get('code'), 'code')
        date = require_nonempty_string(obs.get('date'), 'date')
        source = require_nonempty_string(obs.get('source'), 'source')

        if system == LOINC_SYSTEM and (code == BP_SYSTOLIC or code == BP_DIASTOLIC):
            continue

        if obs_id in existing_ids:
            continue
        if (system, code) in existing_codes:
            continue

        category = normalize_category(obs)

        display = obs.get('display')
        unit = obs.get('unit')
        unit_code = obs.get('unit_code')

        resource = {}
        resource['resourceType'] = 'Observation'
        resource['id'] = obs_id
        resource['status'] = 'final'
        resource['category'] = build_category(category)
        coding = {'system': system, 'code': code}
        if isinstance(display, str):
            coding['display'] = display
        resource['code'] = {'coding': [coding]}
        resource['subject'] = {'reference': subject_reference}
        resource['effectiveDateTime'] = date

        value = obs.get('value')
        if is_number(value):
            resource['valueQuantity'] = build_quantity(value, unit, unit_code)
        elif isinstance(value, str):
            resource['valueString'] = value
        else:
            raise ValueError('value must be a finite number or a string')

        resource['meta'] = build_meta(source)

        new_entry = {
            'fullUrl': 'urn:talos:demo-observation:' + obs_id,
            'resource': resource,
        }
        entries.append(new_entry)
        existing_ids.append(obs_id)
        existing_codes.append((system, code))

    return result
