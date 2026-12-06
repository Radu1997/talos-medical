"""Explicit plausibility checks for adult synthetic demonstration fixtures."""

from copy import deepcopy
from datetime import date
import math

BOUNDS = {'age': (0, 100), 'height': (120, 230), 'weight': (30, 250)}
CODES = {'age': '30525-0', 'height': '8302-2', 'weight': '29463-7'}
UNITS = {'age': 'a', 'height': 'cm', 'weight': 'kg'}
LABELS = {
    'age': {'age', 'age_at_diagnosis', 'age_at_dx'},
    'height': {'height', 'body height'},
    'weight': {'weight', 'body weight'},
}


def validate_values(age, height, weight):
    values = {'age': age, 'height': height, 'weight': weight}
    errors = []
    for k, v in values.items():
        if (
            isinstance(v, bool)
            or not isinstance(v, (int, float))
            or not math.isfinite(v)
            or not BOUNDS[k][0] <= v <= BOUNDS[k][1]
        ):
            errors.append(k + '_out_of_bounds')
    if not errors:
        if age < 18:
            errors.append('pediatric_case_requires_age_specific_anthropometry')
        if not 10 <= weight / (height / 100) ** 2 <= 70:
            errors.append('bmi_outside_demo_range')
    return errors


def repair_demo(bundle, *, decision_date='2026-10-21'):
    result = deepcopy(bundle)
    changes = []
    found = {k: [] for k in BOUNDS}
    kept = []
    patient = next(e['resource'] for e in result['entry'] if e['resource'].get('resourceType') == 'Patient')
    for entry in result['entry']:
        r = entry['resource']
        key = None
        if r.get('resourceType') == 'Observation':
            for k in BOUNDS:
                codes = r.get('code', {}).get('coding', [])
                if (
                    any(c.get('system') == 'http://loinc.org' and c.get('code') == CODES[k] for c in codes)
                    or r.get('code', {}).get('text', '').casefold() in LABELS[k]
                ):
                    key = k
                    break
        if key:
            found[key].append(r)
            changes.append(
                {'field': key, 'original_resource': r, 'action': 'replace_with_canonical_demo_observation'}
            )
        else:
            kept.append(entry)
    values = {'age': 60, 'height': 170, 'weight': 70}
    for key, resources in found.items():
        candidates = []
        for r in resources:
            q = r.get('valueQuantity', {})
            v = q.get('value')
            unit = q.get('code') or q.get('unit')
            if (
                unit == UNITS[key]
                and isinstance(v, (float, int))
                and not isinstance(v, bool)
                and math.isfinite(v)
                and BOUNDS[key][0] <= v <= BOUNDS[key][1]
                and not r.get('dataAbsentReason')
                and r.get('status') != 'entered-in-error'
            ):
                candidates.append(v)
        if candidates and len(set(candidates)) == 1:
            values[key] = candidates[0]
    if not found['age'] and patient.get('birthDate'):
        try:
            birth = date.fromisoformat(patient['birthDate'])
            day = date.fromisoformat(decision_date)
            age = day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))
            if 18 <= age <= 100:
                values['age'] = age
        except ValueError:
            pass
    before = validate_values(**values)
    if before:
        values = {'age': 60, 'height': 170, 'weight': 70}
    old_birth = patient.get('birthDate')
    patient['birthDate'] = f"{date.fromisoformat(decision_date).year - int(values['age'])}-01-01"
    changes.append({'field': 'birthDate', 'original': old_birth, 'replacement': patient['birthDate']})
    for key, value in values.items():
        kept.append(
            {
                'resource': {
                    'resourceType': 'Observation',
                    'id': 'demo-' + key,
                    'status': 'final',
                    'meta': {
                        'tag': [{'system': 'urn:onkorag:provenance', 'code': 'synthetic-demo-imputation'}]
                    },
                    'code': {'coding': [{'system': 'http://loinc.org', 'code': CODES[key]}], 'text': key},
                    'subject': {'reference': 'Patient/' + patient['id']},
                    'effectiveDateTime': decision_date,
                    'valueQuantity': {
                        'value': value,
                        'system': 'http://unitsofmeasure.org',
                        'code': UNITS[key],
                    },
                    'note': [
                        {
                            'text': 'Demo fixture; retained unambiguous in-range measurement or explicitly imputed default. See DQ audit.'
                        }
                    ],
                }
            }
        )
    result['entry'] = kept
    return result, {
        'values': values,
        'errors_after': validate_values(**values),
        'changes': changes,
        'scope': 'Adult demo heuristics, not a medical validation standard; missing/unit-ambiguous values imputed, originals retained in audit.',
    }
