def careplan_min_prob(ranked):
    probabilities = []
    for item in ranked:
        probabilities.append(item["improvement_probability"])
    if probabilities:
        return min(probabilities)
    return None
