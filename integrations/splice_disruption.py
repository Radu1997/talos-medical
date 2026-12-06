def splice_disrupted(splice_quantile, threshold):
    return abs(splice_quantile) >= threshold
