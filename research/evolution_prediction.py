def evolution_prediction(buckets):
    low = 0
    medium = 0
    high = 0
    for bucket in buckets:
        if bucket == "low":
            low += 1
        elif bucket == "medium":
            medium += 1
        else:
            high += 1
    counts = {"low": low, "medium": medium, "high": high}
    if low == 0 and medium == 0 and high == 0:
        dominant = "unknown"
    elif high >= medium and high >= low:
        dominant = "high"
    elif medium >= low:
        dominant = "medium"
    else:
        dominant = "low"
    return {"dominant": dominant, "counts": counts}
