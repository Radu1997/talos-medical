def deviation_outside(lineages, low, high):
    count = 0
    for lineage in lineages:
        value = lineage["deviation"]
        if value < low or value > high:
            count += 1
    return count
