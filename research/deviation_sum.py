def deviation_sum(lineages):
    total = 0
    for item in lineages:
        total += item["deviation"]
    return total
