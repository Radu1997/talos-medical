def _is_bool(value):
    return value is True or value is False


def _check_key(key):
    if _is_bool(key):
        raise TypeError('boolean index not allowed')
    return key


def _safe_get(mapping, key, default=None):
    _check_key(key)
    if mapping is None:
        return default
    try:
        return mapping.get(key, default)
    except AttributeError:
        return default


def _require(mapping, key, label):
    _check_key(key)
    if mapping is None:
        raise ValueError('missing ' + label)
    try:
        present = key in mapping
    except TypeError:
        raise TypeError('boolean index not allowed')
    if not present:
        raise ValueError('missing ' + label)
    return mapping[key]


def _copy_mapping(mapping):
    result = {}
    if mapping is None:
        return result
    for key in mapping.keys():
        _check_key(key)
        result[key] = mapping[key]
    return result


def _copy_links(existing_links):
    copied = []
    if existing_links is None:
        return copied
    for link in existing_links:
        copied.append(_copy_mapping(link))
    return copied


def _timestamps_equal(a, b):
    if a is None or b is None:
        return a is b
    if a == b:
        return True
    try:
        return str(a) == str(b)
    except Exception:
        return False


def validate_linked_specimen_identity(subject, specimen, existing_links, timestamp_key='timestamp'):
    _check_key(timestamp_key)
    errors = []

    subject_id = _require(subject, 'id', 'subject id')
    specimen_id = _require(specimen, 'id', 'specimen id')
    specimen_subject_id = _require(specimen, 'subject_id', 'specimen subject_id')
    subject_ts = _require(subject, timestamp_key, 'subject timestamp')
    specimen_ts = _require(specimen, timestamp_key, 'specimen timestamp')

    if specimen_subject_id != subject_id:
        errors.append('SUBJECT_MISMATCH')

    if not _timestamps_equal(subject_ts, specimen_ts):
        errors.append('TIMESTAMP_MISMATCH')

    links = _copy_links(existing_links)

    matching = []
    for link in links:
        link_specimen_id = _safe_get(link, 'specimen_id')
        if link_specimen_id == specimen_id:
            matching.append(link)

    if not matching:
        errors.append('MISSING_LINK')
        return {'valid': False, 'link': None, 'errors': tuple(errors)}

    distinct_subjects = []
    distinct_timestamps = []
    for link in matching:
        link_subject_id = _safe_get(link, 'subject_id')
        link_ts = _safe_get(link, timestamp_key)
        if link_subject_id not in distinct_subjects:
            distinct_subjects.append(link_subject_id)
        found_ts = False
        for existing_ts in distinct_timestamps:
            if _timestamps_equal(existing_ts, link_ts):
                found_ts = True
                break
        if not found_ts:
            distinct_timestamps.append(link_ts)

    if len(distinct_subjects) > 1 or len(distinct_timestamps) > 1:
        errors.append('AMBIGUOUS_LINK')

    chosen = None
    for link in matching:
        link_subject_id = _safe_get(link, 'subject_id')
        link_ts = _safe_get(link, timestamp_key)
        if link_subject_id != subject_id:
            continue
        if not _timestamps_equal(link_ts, subject_ts):
            continue
        if not _timestamps_equal(link_ts, specimen_ts):
            continue
        chosen = link
        break

    if chosen is None and 'MISSING_LINK' not in errors:
        errors.append('MISSING_LINK')

    if errors:
        return {'valid': False, 'link': None, 'errors': tuple(errors)}

    return {'valid': True, 'link': chosen, 'errors': ()}


def resolve_specimen_identity(specimen_id, existing_links, timestamp_key='timestamp'):
    _check_key(timestamp_key)
    if _is_bool(specimen_id):
        raise TypeError('boolean index not allowed')

    links = _copy_links(existing_links)

    matching = []
    for link in links:
        if _safe_get(link, 'specimen_id') == specimen_id:
            matching.append(link)

    if not matching:
        return None

    distinct_subjects = []
    distinct_timestamps = []
    for link in matching:
        link_subject_id = _safe_get(link, 'subject_id')
        link_ts = _safe_get(link, timestamp_key)
        if link_subject_id not in distinct_subjects:
            distinct_subjects.append(link_subject_id)
        found_ts = False
        for existing_ts in distinct_timestamps:
            if _timestamps_equal(existing_ts, link_ts):
                found_ts = True
                break
        if not found_ts:
            distinct_timestamps.append(link_ts)

    if len(distinct_subjects) != 1 or len(distinct_timestamps) != 1:
        return None

    chosen = matching[0]
    metadata = {}
    for key in chosen.keys():
        _check_key(key)
        if key == 'subject_id' or key == 'specimen_id' or key == timestamp_key:
            continue
        metadata[key] = chosen[key]

    return {
        'subject_id': distinct_subjects[0],
        'specimen_id': specimen_id,
        'timestamp': distinct_timestamps[0],
        'metadata': metadata,
    }


def test_linked_specimen_identity_v2():
    subject = {'id': 'S1', 'timestamp': '2025-01-01T00:00:00Z', 'extra': 'meta'}
    specimen = {'id': 'SP1', 'subject_id': 'S1', 'timestamp': '2025-01-01T00:00:00Z'}
    links = [
        {'subject_id': 'S1', 'specimen_id': 'SP1', 'timestamp': '2025-01-01T00:00:00Z', 'extra_link': 42}
    ]
    original_subject = dict(subject)
    original_specimen = dict(specimen)
    original_links = [dict(link) for link in links]

    result = validate_linked_specimen_identity(subject, specimen, links)
    assert result['valid'] is True
    assert result['link']['extra_link'] == 42
    assert result['errors'] == ()

    assert subject == original_subject
    assert specimen == original_specimen
    assert links == original_links

    bad_specimen = dict(specimen, subject_id='S2')
    res = validate_linked_specimen_identity(subject, bad_specimen, links)
    assert res['valid'] is False and 'SUBJECT_MISMATCH' in res['errors']

    bad_time = dict(specimen, timestamp='2025-01-02T00:00:00Z')
    res = validate_linked_specimen_identity(subject, bad_time, links)
    assert res['valid'] is False and 'TIMESTAMP_MISMATCH' in res['errors']

    ambiguous = links + [{'subject_id': 'S2', 'specimen_id': 'SP1', 'timestamp': '2025-01-01T00:00:00Z'}]
    res = validate_linked_specimen_identity(subject, specimen, ambiguous)
    assert res['valid'] is False and 'AMBIGUOUS_LINK' in res['errors']

    try:
        _ = subject[True]
        assert False, 'Boolean index not rejected'
    except (TypeError, KeyError):
        pass

    res = validate_linked_specimen_identity(subject, specimen, [])
    assert res['valid'] is False and 'MISSING_LINK' in res['errors']

    resolved = resolve_specimen_identity('SP1', links)
    assert resolved['subject_id'] == 'S1'
    assert resolve_specimen_identity('SP1', []) is None

    return True


test_linked_specimen_identity_v2()
