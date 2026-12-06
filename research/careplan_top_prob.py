def careplan_top_prob(ranked):
    for item in ranked:
        if item["rank"] == 1:
            return item["improvement_probability"]
    return None
