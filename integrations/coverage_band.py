def coverage_band(rate):
    return "full" if rate >= 1.0 else "none" if rate <= 0 else "partial"
