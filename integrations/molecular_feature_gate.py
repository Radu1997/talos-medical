def _is_valid_number(value):
    if value is None:
        return False
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    if value != value:
        return False
    if value == float('inf') or value == float('-inf'):
        return False
    if value < 0:
        return False
    return True


def feature_status(available_at, cutoff, supported, checksum_ok, axis_ok):
    if not isinstance(supported, bool) or not isinstance(checksum_ok, bool) or not isinstance(axis_ok, bool):
        raise ValueError
    if not _is_valid_number(cutoff):
        raise ValueError
    if available_at is not None and not _is_valid_number(available_at):
        raise ValueError
    if available_at is None:
        return 'missing'
    if not supported:
        return 'unsupported'
    if available_at > cutoff:
        return 'late'
    if not checksum_ok or not axis_ok:
        return 'incompatible'
    return 'ready'