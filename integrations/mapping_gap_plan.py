def plan_mapping_gaps(data):
    if not isinstance(data, dict):
        raise ValueError('data must be a dict')
    required_ints = ('cache_missing', 'invalid_snvs', 'unmapped_variants', 'verified_sequences')
    for key in required_ints:
        if key not in data:
            raise ValueError('missing required key: ' + key)
        value = data[key]
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError('invalid value for ' + key)
        if value < 0:
            raise ValueError('negative value for ' + key)
    if 'local_boltz_available' not in data:
        raise ValueError('missing required key: local_boltz_available')
    available = data['local_boltz_available']
    if not isinstance(available, bool):
        raise ValueError('invalid value for local_boltz_available')

    cache_missing = data['cache_missing']
    invalid_snvs = data['invalid_snvs']
    unmapped_variants = data['unmapped_variants']
    verified_sequences = data['verified_sequences']

    actions = []
    if invalid_snvs > 0:
        actions.append({'id': 'review_invalid_snvs', 'role': 'training_data', 'count': invalid_snvs, 'status': 'pending'})
    if cache_missing > 0:
        actions.append({'id': 'populate_reference_cache', 'role': 'variant_mapping', 'count': cache_missing, 'status': 'pending'})
    if unmapped_variants > 0:
        actions.append({'id': 'review_unmapped_variants', 'role': 'variant_mapping', 'count': unmapped_variants, 'status': 'pending'})

    any_gap = invalid_snvs > 0 or cache_missing > 0 or unmapped_variants > 0
    runnable = verified_sequences > 0 and available

    if verified_sequences > 0 and not available:
        actions.append({'id': 'provide_local_boltz', 'role': 'variant_mapping', 'count': verified_sequences, 'status': 'pending'})
    if runnable:
        actions.append({'id': 'queue_verified_sequences', 'role': 'variant_mapping', 'count': verified_sequences, 'status': 'pending'})
    if verified_sequences == 0:
        actions.append({'id': 'review_missing_sequence_evidence', 'role': 'training_data', 'count': 0, 'status': 'pending'})

    if runnable and any_gap:
        status = 'partial_ready'
    elif runnable and not any_gap:
        status = 'ready_for_local_execution'
    elif not runnable and (any_gap or verified_sequences > 0):
        status = 'blocked'
    else:
        status = 'unresolved'

    return {
        'status': status,
        'actions': actions,
        'folds_completed': 0,
        'external_execution_allowed': False,
    }
