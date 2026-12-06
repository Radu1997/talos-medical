def dispatch_pending_folds(plan, adapter):
    pending = plan['pending']
    results = {}
    for item in pending:
        key = item['cache_key']
        results[key] = adapter.get(key, item)
    return {'total_pending': len(pending), 'results': results}
