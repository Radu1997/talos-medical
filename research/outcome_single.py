def outcome_single(lineages):
    if not lineages:
        return True
    target = lineages[0]["outcome"]
    for lineage in lineages[1:]:
        if lineage["outcome"] != target:
            return False
    return True
