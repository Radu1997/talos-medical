def aggregate_scores(scores):
    abs_quantiles = []
    abs_raws = []
    for item in scores:
        abs_quantiles.append(abs(item['quantile']))
        abs_raws.append(abs(item['raw']))
    return {
        'max_abs_quantile': max(abs_quantiles),
        'mean_abs_raw': sum(abs_raws) / len(abs_raws)
    }
