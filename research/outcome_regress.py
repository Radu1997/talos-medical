def outcome_regress(lineages):
    result = []
    for item in lineages:
        if item.get("outcome") == "regress":
            result.append(item)
    return result
