def study_top_over(studies, threshold):
    total = 0
    for study in studies:
        result = study.get("result", {})
        if result.get("top_probability", 0) > threshold:
            total += 1
    return total
