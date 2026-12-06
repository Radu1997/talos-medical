def study_prob_below(studies, threshold):
    count = 0
    for study in studies:
        result = study.get("result", {})
        top_probability = result.get("top_probability", 0)
        if top_probability < threshold:
            count += 1
    return count
