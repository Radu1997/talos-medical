def careplan_max_prob(ranked):
    values = []
    for item in ranked:
        values.append(item["improvement_probability"])
    if not values:
        return None
    return max(values)
