def careplan_prob(ranked, careplan_id):
    for item in ranked:
        if item["id"] == careplan_id:
            return item["improvement_probability"]
    return None
