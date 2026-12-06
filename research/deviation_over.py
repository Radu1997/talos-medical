def deviation_over(lineages, threshold):
    count = 0
    for lineage in lineages:
        if lineage["deviation"] > threshold:
            count = count + 1
    return count
