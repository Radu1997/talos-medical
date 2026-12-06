def careplan_prob_sum(ranked):
    total = 0
    for item in ranked:
        total += item["improvement_probability"]
    return total
