def effect_direction(quantile):
    if quantile >= 0.5:
        return "gain"
    if quantile <= -0.5:
        return "loss"
    return "neutral"
