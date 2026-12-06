def careplan_count_below(ranked, threshold):
    count = 0
    for record in ranked:
        if record["improvement_probability"] < threshold:
            count += 1
    return count
