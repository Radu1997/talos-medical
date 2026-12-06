def mean_deviation(lineages):
    if not lineages:
        return 0.0
    total = 0.0
    count = 0
    for item in lineages:
        total = total + item["deviation"]
        count = count + 1
    return total / count
