def deviation_negative(lineages):
    count = 0
    for record in lineages:
        if record["deviation"] < 0:
            count += 1
    return count
