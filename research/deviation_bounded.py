def deviation_bounded(lineages, limit):
    count = 0
    for item in lineages:
        if item["deviation"] <= limit:
            count = count + 1
    return count
