def outcome_count(lineages):
    counts = {"progress": 0, "regress": 0}
    for lineage in lineages:
        outcome = lineage["outcome"]
        if outcome == "progress":
            counts["progress"] += 1
        elif outcome == "regress":
            counts["regress"] += 1
    return counts
