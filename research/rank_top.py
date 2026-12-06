def rank_top(ranked):
    for item in ranked:
        if item["rank"] == 1:
            return item["id"]
    return None
