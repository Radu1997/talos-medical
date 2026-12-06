def outcome_rate(lineages, outcome):
    if len(lineages) == 0:
        return 0.0
    count = 0
    for item in lineages:
        if item["outcome"] == outcome:
            count += 1
    return count / len(lineages)
