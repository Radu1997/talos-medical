def outcome_distinct(lineages):
    seen = set()
    outcomes = []
    for lineage in lineages:
        outcome = lineage.get('outcome')
        if outcome not in seen:
            seen.add(outcome)
            outcomes.append(outcome)
    return outcomes
