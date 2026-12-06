def fold_success_rate(completed, failed):
    total = completed + failed
    if total == 0:
        return 0.0
    return completed / total
