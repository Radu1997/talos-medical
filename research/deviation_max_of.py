def deviation_max_of(lineages):
    if not lineages:
        return 0.0
    best = lineages[0]["deviation"]
    for item in lineages:
        deviation = item["deviation"]
        if deviation > best:
            best = deviation
    return best
