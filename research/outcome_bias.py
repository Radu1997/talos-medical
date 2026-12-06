def outcome_bias(progress_rate):
    if progress_rate > 0.8:
        return "progress_skewed"
    if progress_rate < 0.2:
        return "regress_skewed"
    return "balanced"
