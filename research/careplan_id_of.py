def careplan_id_of(ranked, rank):
    for item in ranked:
        if item["rank"] == rank:
            return item["id"]
    return None
