def coverage_resolution(regulatory_done, coverage_rate, missing_confidence):
    if not regulatory_done:
        return "blocked"
    if missing_confidence > 0:
        return "unavailable"
    if coverage_rate >= 1.0:
        return "complete"
    return "partial"
