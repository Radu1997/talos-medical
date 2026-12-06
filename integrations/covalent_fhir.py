"""Attach covalent assay or model evidence to research FHIR bundles as observations."""
from copy import deepcopy
import hashlib
import json
import re

PROFILE = 'urn:onkorag:StructureDefinition/covalent-kinetic-potency'
CODE_SYSTEM = 'urn:onkorag:covalent-kinetic'
PROVENANCE_SYSTEM = 'urn:talos:provenance'
UCUM_SYSTEM = 'http://unitsofmeasure.org'
CATEGORY_SYSTEM = 'http://terminology.hl7.org/CodeSystem/observation-category'
PARAMETER_EXTENSION = 'urn:onkorag:covalent-parameters'
FULL_URL_PREFIX = 'urn:onkorag:covalent-observation:'

def _is_clean_string(value):
    return isinstance(value, str) and len(value) > 0 and value == value.strip()

def _is_valid_iso_date(value):
    if not isinstance(value, str):
        return False
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return False
    parts = value.split('-')
    year = int(parts[0])
    month = int(parts[1])
    day = int(parts[2])
    if month < 1 or month > 12:
        return False
    if day < 1 or day > 31:
        return False
    if month in (4, 6, 9, 11) and day > 30:
        return False
    if month == 2:
        leap = (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)
        if day > (29 if leap else 28):
            return False
    return True

def _is_positive_finite_number(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    if value != value:
        return False
    if value == float('inf') or value == float('-inf'):
        return False
    return value > 0

def _is_lower_hex64(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None

def _validate_label(label):
    if not isinstance(label, dict):
        raise ValueError('label must be a dict')
    status = label.get('status')
    if status not in ('toy', 'measured', 'physics'):
        raise ValueError('label status must be toy, measured or physics')
    for key in ('drug', 'gene', 'hgvs', 'warhead', 'source'):
        if not _is_clean_string(label.get(key)):
            raise ValueError('label ' + key + ' must be a clean non-empty string')
    tier = label.get('tier')
    if isinstance(tier, bool) or not isinstance(tier, int):
        raise ValueError('label tier must be an int')
    if tier < 1 or tier > 3:
        raise ValueError('label tier must be between 1 and 3')
    for key in ('ki_M', 'k_inact_s', 'efficiency_M^-1_s^-1'):
        if not _is_positive_finite_number(label.get(key)):
            raise ValueError('label ' + key + ' must be a positive finite number')
    generator_hash = label.get('generator_hash')
    if generator_hash is not None:
        if not _is_lower_hex64(generator_hash):
            raise ValueError('generator_hash must be a lowercase 64-character hex string')
    if status == 'toy':
        if generator_hash is None:
            raise ValueError('toy status requires generator_hash')
    return True

def build_covalent_observations(labels, patient_reference, decision_date):
    '''Return Observation resources for toy or measured kinetic labels.'''
    if not isinstance(labels, list):
        raise ValueError('labels must be a list')
    if not _is_clean_string(patient_reference):
        raise ValueError('patient_reference must be a clean non-empty string')
    if not _is_valid_iso_date(decision_date):
        raise ValueError('decision_date must be a valid ISO date')
    observations = []
    for label in labels:
        _validate_label(label)
        drug = label['drug']
        gene = label['gene']
        status = label['status']
        source = label['source']
        efficiency = label['efficiency_M^-1_s^-1']
        tier = label['tier']
        ki_M = label['ki_M']
        k_inact_s = label['k_inact_s']
        hgvs = label['hgvs']
        warhead = label['warhead']
        generator_hash = label.get('generator_hash')
        raw = patient_reference + '|' + gene + '|' + drug + '|' + status + '|' + source
        observation_id = hashlib.sha256(raw.encode()).hexdigest()[:16]
        params = {
            'drug': drug,
            'gene': gene,
            'hgvs': hgvs,
            'warhead': warhead,
            'tier': tier,
            'ki_M': ki_M,
            'k_inact_s': k_inact_s,
            'status': status,
            'source': source,
            'generator_hash': generator_hash,
        }
        extension_value = json.dumps(
            params,
            sort_keys=True,
            separators=(',', ':'),
        )
        observation = {
            'resourceType': 'Observation',
            'id': observation_id,
            'meta': {
                'profile': [PROFILE],
                'tag': [
                    {
                        'system': PROVENANCE_SYSTEM,
                        'code': status,
                    }
                ],
            },
            'status': 'final',
            'category': [
                {
                    'coding': [
                        {
                            'system': CATEGORY_SYSTEM,
                            'code': 'laboratory',
                            'display': 'Laboratory',
                        }
                    ]
                }
            ],
            'code': {
                'coding': [
                    {
                        'system': CODE_SYSTEM,
                        'code': 'kinact-over-KI',
                        'display': 'Covalent kinetic efficiency k_inact/K_I',
                    }
                ]
            },
            'subject': {
                'reference': patient_reference,
            },
            'effectiveDateTime': decision_date,
            'valueQuantity': {
                'value': efficiency,
                'unit': 'M^-1 s^-1',
                'system': UCUM_SYSTEM,
                'code': 'L.mol-1.s-1',
            },
            'note': [
                {
                    'text': 'Source: ' + source + '; status: ' + status + '; not a clinical recommendation.'
                }
            ],
            'extension': [
                {
                    'url': PARAMETER_EXTENSION,
                    'valueString': extension_value,
                }
            ],
        }
        observations.append(observation)
    return observations

def attach_covalent_observations(bundle, labels, decision_date):
    '''Return a deep copy of the Bundle with covalent Observations added.'''
    if not isinstance(bundle, dict):
        raise ValueError('bundle must be a dict')
    result = deepcopy(bundle)
    entry = result.get('entry')
    if not isinstance(entry, list):
        raise ValueError('bundle.entry must be a list')
    patient_entry = None
    patient_count = 0
    for item in entry:
        if not isinstance(item, dict):
            continue
        resource = item.get('resource')
        if isinstance(resource, dict) and resource.get('resourceType') == 'Patient':
            patient_count += 1
            patient_entry = item
    if patient_count != 1:
        raise ValueError('bundle must contain exactly one Patient')
    full_url = patient_entry.get('fullUrl')
    if _is_clean_string(full_url):
        patient_reference = full_url
    else:
        resource = patient_entry.get('resource')
        patient_id = resource.get('id')
        if not _is_clean_string(patient_id):
            raise ValueError('Patient entry requires a clean fullUrl or resource.id')
        patient_reference = 'Patient/' + patient_id
    observations = build_covalent_observations(labels, patient_reference, decision_date)
    for observation in observations:
        observation_id = observation.get('id')
        full_url = FULL_URL_PREFIX + observation_id
        skip = False
        for item in entry:
            if not isinstance(item, dict):
                continue
            if item.get('fullUrl') == full_url:
                skip = True
                break
            resource = item.get('resource')
            if isinstance(resource, dict) and resource.get('id') == observation_id:
                skip = True
                break
        if not skip:
            entry.append({'fullUrl': full_url, 'resource': observation})
    return result

def attach_cohort_observations(bundle, labels):
    """Attach observations for many patients; each label names its patient_reference."""
    if not isinstance(bundle, dict):
        raise ValueError('bundle must be a dict')
    result = deepcopy(bundle)
    entry = result.get('entry')
    if not isinstance(entry, list):
        raise ValueError('bundle.entry must be a list')
    references = set()
    for item in entry:
        if not isinstance(item, dict):
            continue
        resource = item.get('resource')
        if isinstance(resource, dict) and resource.get('resourceType') == 'Patient':
            full_url = item.get('fullUrl')
            if _is_clean_string(full_url):
                references.add(full_url)
            patient_id = resource.get('id')
            if _is_clean_string(patient_id):
                references.add('Patient/' + patient_id)
    if not references:
        raise ValueError('bundle must contain at least one Patient')
    if not isinstance(labels, list) or not labels:
        raise ValueError('labels must be a non-empty list')
    observations = []
    for label in labels:
        if not isinstance(label, dict):
            raise ValueError('label must be a dict')
        reference = label.get('patient_reference')
        if not _is_clean_string(reference):
            raise ValueError('label patient_reference must be a clean non-empty string')
        if reference not in references:
            raise ValueError('label patient_reference does not match a bundle Patient')
        if not _is_valid_iso_date(label.get('decision_date')):
            raise ValueError('label decision_date must be a valid ISO date')
        observations.extend(build_covalent_observations([label], reference, label['decision_date']))
    for observation in observations:
        observation_id = observation.get('id')
        full_url = FULL_URL_PREFIX + observation_id
        skip = False
        for item in entry:
            if not isinstance(item, dict):
                continue
            if item.get('fullUrl') == full_url:
                skip = True
                break
            resource = item.get('resource')
            if isinstance(resource, dict) and resource.get('id') == observation_id:
                skip = True
                break
        if not skip:
            entry.append({'fullUrl': full_url, 'resource': observation})
    return result
