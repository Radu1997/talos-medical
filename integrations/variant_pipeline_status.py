def summarize_variant_pipeline(rows):
    if not isinstance(rows, list):
        raise ValueError('rows must be a list')
    completed = 0
    pending = 0
    failed = 0
    unresolved = 0
    for row in rows:
        status = None
        if isinstance(row, dict):
            status = row.get('status')
        if status == 'completed':
            completed = completed + 1
        elif status == 'queued' or status == 'running':
            pending = pending + 1
        elif status == 'failed':
            failed = failed + 1
        else:
            unresolved = unresolved + 1
    total = len(rows)
    if total == 0:
        overall = 'empty'
    elif pending > 0:
        overall = 'running'
    elif completed == total:
        overall = 'completed'
    elif completed > 0:
        overall = 'partial'
    else:
        overall = 'unresolved'
    return {
        'status': overall,
        'total': total,
        'completed': completed,
        'pending': pending,
        'failed': failed,
        'unresolved': unresolved,
    }
