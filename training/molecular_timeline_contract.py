def validate_molecular_timeline(timeline):
    if not isinstance(timeline, list) or len(timeline) != 10:
        raise ValueError('timeline must be a list of length 10')
    variant_states = 0
    events_count = 0
    observed_states = 0
    administered_treatments = 0
    for expected in range(10):
        row = timeline[expected]
        if not isinstance(row, dict):
            raise ValueError('each timeline row must be a dict')
        if row.get('index') != expected:
            raise ValueError('row index must equal expected position')
        molecular_state = row.get('molecular_state')
        if not isinstance(molecular_state, dict):
            raise ValueError('molecular_state must be a dict')
        variants = molecular_state.get('variants')
        if not isinstance(variants, list) or len(variants) < 2:
            raise ValueError('variants must be a list of length at least 2')
        events = molecular_state.get('events')
        if not isinstance(events, list):
            raise ValueError('events must be a list')
        if molecular_state.get('treatment_administered') is not False:
            raise ValueError('treatment_administered must be exactly False')
        phase = molecular_state.get('treatment_phase')
        if not isinstance(phase, str):
            raise ValueError('treatment_phase must be a string')
        if expected == 3:
            if phase != 'careplan_1_proposal':
                raise ValueError('index 3 phase must be careplan_1_proposal')
        if expected == 7:
            if phase != 'careplan_2_proposal':
                raise ValueError('index 7 phase must be careplan_2_proposal')
        if expected != 3 and phase == 'careplan_1_proposal':
            raise ValueError('careplan_1_proposal must occur only at index 3')
        if expected != 7 and phase == 'careplan_2_proposal':
            raise ValueError('careplan_2_proposal must occur only at index 7')
        for variant in variants:
            if not isinstance(variant, dict):
                raise ValueError('each variant must be a dict')
            if variant.get('observed') is not False:
                raise ValueError('variant observed must be exactly False')
            clone_fraction = variant.get('clone_fraction')
            if clone_fraction is not None:
                if isinstance(clone_fraction, bool) or not isinstance(clone_fraction, (int, float)):
                    raise ValueError('clone_fraction must be None or a non-bool number')
                if clone_fraction < 0 or clone_fraction > 1:
                    raise ValueError('clone_fraction must be within 0 and 1')
            variant_states = variant_states + 1
        for event in events:
            if not isinstance(event, dict):
                raise ValueError('each event must be a dict')
            if event.get('observed') is not False:
                raise ValueError('event observed must be exactly False')
            if event.get('causal_claim') is not False:
                raise ValueError('event causal_claim must be exactly False')
            events_count = events_count + 1
        if molecular_state.get('treatment_administered') is not False:
            administered_treatments = administered_treatments + 1
    return {
        'status': 'valid',
        'timestamps': 10,
        'variant_states': variant_states,
        'events': events_count,
        'careplan_indices': [3, 7],
        'observed_states': observed_states,
        'administered_treatments': administered_treatments,
    }
