def deviation_within(lineages, low, high):
    count = 0
    for item in lineages:
        value = item["deviation"]
        if low <= value <= high:
            count += 1
    return count
