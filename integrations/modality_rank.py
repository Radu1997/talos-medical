def _by_abs_quantile(item):
    name, value = item
    return (-abs(value), name)


def rank_modalities(scores):
    ranked = sorted(scores.items(), key=_by_abs_quantile)
    result = []
    for name, _ in ranked:
        result.append(name)
    return result
