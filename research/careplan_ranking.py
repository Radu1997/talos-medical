def _improvement_probability(candidate):
    return candidate["improvement_probability"]


def rank_careplans(candidates):
    ordered = sorted(candidates, key=_improvement_probability, reverse=True)
    ranked = []
    for position, candidate in enumerate(ordered, 1):
        ranked.append({
            "id": candidate["id"],
            "improvement_probability": candidate["improvement_probability"],
            "rank": position,
        })
    return ranked
