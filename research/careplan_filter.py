def careplan_filter(careplans, threshold):
    result = []
    for careplan in careplans:
        if careplan["improvement_probability"] >= threshold:
            result.append(careplan)
    return result
