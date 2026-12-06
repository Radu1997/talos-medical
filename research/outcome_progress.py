def outcome_progress(lineages):
    result = []
    for lineage in lineages:
        if lineage["outcome"] == "progress":
            result.append(lineage)
    return result
