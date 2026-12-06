def careplan_count_over(ranked, threshold):
    count = 0
    for item in ranked:
        if item["improvement_probability"] >= threshold:
            count = count + 1
    return count
