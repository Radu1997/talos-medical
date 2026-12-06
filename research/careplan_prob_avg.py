def careplan_prob_avg(ranked):
    if not ranked:
        return 0.0
    total = 0.0
    for item in ranked:
        total += item["improvement_probability"]
    return total / len(ranked)
