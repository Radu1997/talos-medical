def deviation_nonzero(lineages):
    count = 0
    for lineage in lineages:
        if lineage["deviation"] != 0:
            count = count + 1
    return count
