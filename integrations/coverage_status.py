def coverage_status(completed, total):
    if total > 0 and completed == total:
        return "full"
    if completed == 0:
        return "none"
    return "partial"
