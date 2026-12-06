def careplan_rank_max(ranked):
    ranks = []
    for item in ranked:
        ranks.append(item["rank"])
    if not ranks:
        return None
    return max(ranks)
