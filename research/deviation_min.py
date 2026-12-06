def deviation_min(lineages):
    deviations = [item["deviation"] for item in lineages]
    if not deviations:
        return 0.0
    return min(deviations)
