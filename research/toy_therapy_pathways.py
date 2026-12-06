def enumerate_toy_pathways(modalities):
    if not isinstance(modalities, list):
        raise ValueError('modalities must be a list')
    seen = []
    for m in modalities:
        if m != 'OP' and m != 'ST':
            raise ValueError('modalities may only contain OP and ST')
        if m in seen:
            raise ValueError('modalities must be unique')
        seen.append(m)
    if 'OP' not in seen or 'ST' not in seen:
        raise ValueError('modalities must contain both OP and ST')
    result = []
    result.append({
        'family': 'OP_only',
        'sequence': ['OP'],
        'observed': False,
        'provenance': 'explicit_toy_assumption',
        'clinical_recommendation': False,
        'eligibility_status': 'unavailable',
        'numeric_effects': 'unavailable'
    })
    result.append({
        'family': 'ST_only',
        'sequence': ['ST'],
        'observed': False,
        'provenance': 'explicit_toy_assumption',
        'clinical_recommendation': False,
        'eligibility_status': 'unavailable',
        'numeric_effects': 'unavailable'
    })
    result.append({
        'family': 'OP_then_ST',
        'sequence': ['OP', 'ST'],
        'observed': False,
        'provenance': 'explicit_toy_assumption',
        'clinical_recommendation': False,
        'eligibility_status': 'unavailable',
        'numeric_effects': 'unavailable'
    })
    result.append({
        'family': 'ST_then_OP',
        'sequence': ['ST', 'OP'],
        'observed': False,
        'provenance': 'explicit_toy_assumption',
        'clinical_recommendation': False,
        'eligibility_status': 'unavailable',
        'numeric_effects': 'unavailable'
    })
    result.append({
        'family': 'OP_plus_ST',
        'sequence': ['OP+ST'],
        'observed': False,
        'provenance': 'explicit_toy_assumption',
        'clinical_recommendation': False,
        'eligibility_status': 'unavailable',
        'numeric_effects': 'unavailable'
    })
    return result
