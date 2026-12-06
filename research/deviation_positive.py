def deviation_positive(lineages):
    count = 0
    for item in lineages:
        if item['deviation'] > 0:
            count += 1
    return count
