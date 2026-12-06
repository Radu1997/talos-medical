def deviation_avg(lineages):
    total = 0.0
    for item in lineages:
        total = total + item['deviation']
    if len(lineages) == 0:
        return 0.0
    return total / len(lineages)
