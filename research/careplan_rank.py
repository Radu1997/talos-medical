def careplan_rank(ranked, careplan_id):
    rank = 1
    for item in ranked:
        if item["id"] == careplan_id:
            return rank
        rank = rank + 1
    return None
