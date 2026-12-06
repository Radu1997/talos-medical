def careplan_rank_min(ranked):
    values = []
    for item in ranked:
        values.append(item["rank"])
    if not values:
        return None
    return min(values)
