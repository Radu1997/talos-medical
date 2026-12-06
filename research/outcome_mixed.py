def outcome_mixed(lineages):
    has_progress = False
    has_regress = False
    for record in lineages:
        outcome = record["outcome"]
        if outcome == "progress":
            has_progress = True
        elif outcome == "regress":
            has_regress = True
    return has_progress and has_regress
