import math


def _is_number(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return math.isfinite(value)
    return False


def _is_nonnegative_number(value):
    return _is_number(value) and value >= 0


def _is_positive_number(value):
    return _is_number(value) and value > 0


def _validate_patient(patient):
    if not isinstance(patient, dict):
        raise ValueError('patient must be a dict')
    if 'age' not in patient:
        raise ValueError('patient missing age')
    age = patient['age']
    if not _is_nonnegative_number(age):
        raise ValueError('patient age must be a nonnegative finite number')
    if 'weight_kg' not in patient:
        raise ValueError('patient missing weight_kg')
    weight_kg = patient['weight_kg']
    if not _is_positive_number(weight_kg):
        raise ValueError('patient weight_kg must be a positive finite number')
    if 'bsa_m2' not in patient:
        raise ValueError('patient missing bsa_m2')
    bsa_m2 = patient['bsa_m2']
    if not _is_positive_number(bsa_m2):
        raise ValueError('patient bsa_m2 must be a positive finite number')
    if 'conditions' not in patient:
        raise ValueError('patient missing conditions')
    conditions = patient['conditions']
    if not isinstance(conditions, list):
        raise ValueError('patient conditions must be a list')
    seen = []
    for condition in conditions:
        if not isinstance(condition, str):
            raise ValueError('patient conditions must be strings')
        if condition in seen:
            raise ValueError('patient conditions must be unique')
        seen.append(condition)
    if 'labs' not in patient:
        raise ValueError('patient missing labs')
    labs = patient['labs']
    if not isinstance(labs, dict):
        raise ValueError('patient labs must be a dict')
    return age, weight_kg, bsa_m2, conditions, labs


def _validate_rule(rule):
    if not isinstance(rule, dict):
        raise ValueError('rule must be a dict')
    if 'drug' not in rule:
        raise ValueError('rule missing drug')
    drug = rule['drug']
    if not isinstance(drug, str) or drug == '':
        raise ValueError('rule drug must be a nonempty string')
    if 'source' not in rule:
        raise ValueError('rule missing source')
    source = rule['source']
    if not isinstance(source, str) or source == '':
        raise ValueError('rule source must be a nonempty string')
    if 'reviewed' not in rule:
        raise ValueError('rule missing reviewed')
    if rule['reviewed'] is not True:
        raise ValueError('rule must be reviewed')
    if 'minimum_age' not in rule:
        raise ValueError('rule missing minimum_age')
    minimum_age = rule['minimum_age']
    if not _is_nonnegative_number(minimum_age):
        raise ValueError('rule minimum_age must be a nonnegative finite number')
    if 'required_labs' not in rule:
        raise ValueError('rule missing required_labs')
    required_labs = rule['required_labs']
    if not isinstance(required_labs, dict):
        raise ValueError('rule required_labs must be a dict')
    for name in required_labs:
        if not isinstance(name, str):
            raise ValueError('rule required_labs keys must be strings')
        bounds = required_labs[name]
        if not isinstance(bounds, dict):
            raise ValueError('rule required_labs values must be dicts')
        for key in bounds:
            if key != 'min' and key != 'max':
                raise ValueError('rule required_labs bounds may only contain min and max')
        if 'min' in bounds:
            if not _is_number(bounds['min']):
                raise ValueError('rule required_labs min must be a finite number')
        if 'max' in bounds:
            if not _is_number(bounds['max']):
                raise ValueError('rule required_labs max must be a finite number')
    if 'contraindicated_conditions' not in rule:
        raise ValueError('rule missing contraindicated_conditions')
    contraindicated = rule['contraindicated_conditions']
    if not isinstance(contraindicated, list):
        raise ValueError('rule contraindicated_conditions must be a list')
    for condition in contraindicated:
        if not isinstance(condition, str):
            raise ValueError('rule contraindicated_conditions must be strings')
    if 'dose' not in rule:
        raise ValueError('rule missing dose')
    dose = rule['dose']
    if not isinstance(dose, dict):
        raise ValueError('rule dose must be a dict')
    if 'basis' not in dose:
        raise ValueError('rule dose missing basis')
    basis = dose['basis']
    if basis != 'fixed' and basis != 'mg_kg' and basis != 'mg_m2':
        raise ValueError('rule dose basis must be fixed, mg_kg, or mg_m2')
    if 'value' not in dose:
        raise ValueError('rule dose missing value')
    value = dose['value']
    if not _is_positive_number(value):
        raise ValueError('rule dose value must be a positive finite number')
    if 'unit' not in dose:
        raise ValueError('rule dose missing unit')
    unit = dose['unit']
    if not isinstance(unit, str) or unit == '':
        raise ValueError('rule dose unit must be a nonempty string')
    maximum = None
    if 'maximum' in dose:
        maximum = dose['maximum']
        if not _is_positive_number(maximum):
            raise ValueError('rule dose maximum must be a positive finite number')
    return drug, source, minimum_age, required_labs, contraindicated, basis, value, unit, maximum


def calculate_drug_eligibility(patient, rule):
    age, weight_kg, bsa_m2, conditions, labs = _validate_patient(patient)
    drug, source, minimum_age, required_labs, contraindicated, basis, value, unit, maximum = _validate_rule(rule)

    reasons = []

    if age < minimum_age:
        reasons.append('age_below_minimum')

    for condition in contraindicated:
        if condition in conditions:
            reasons.append('contraindicated_condition:' + condition)

    for name in required_labs:
        bounds = required_labs[name]
        if name not in labs:
            reasons.append('missing_lab:' + name)
            continue
        lab_value = labs[name]
        if not _is_number(lab_value):
            reasons.append('missing_lab:' + name)
            continue
        if 'min' in bounds and lab_value < bounds['min']:
            reasons.append('lab_below_minimum:' + name)
            continue
        if 'max' in bounds and lab_value > bounds['max']:
            reasons.append('lab_above_maximum:' + name)
            continue

    if len(reasons) > 0:
        return {
            'drug': drug,
            'source': source,
            'status': 'ineligible_or_unresolved',
            'dose': None,
            'reasons': reasons,
            'administered': False,
            'clinical_recommendation': False,
        }

    if basis == 'fixed':
        computed = value
    elif basis == 'mg_kg':
        computed = value * weight_kg
    else:
        computed = value * bsa_m2

    capped = False
    if maximum is not None and computed > maximum:
        computed = maximum
        capped = True

    return {
        'drug': drug,
        'source': source,
        'status': 'eligible',
        'dose': {
            'value': computed,
            'unit': unit,
            'basis': basis,
            'capped': capped,
        },
        'reasons': [],
        'administered': False,
        'clinical_recommendation': False,
    }
