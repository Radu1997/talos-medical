def rank_gap(ranked):
    if len(ranked) < 2:
        return 0.0
    return ranked[0]["improvement_probability"] - ranked[1]["improvement_probability"]
