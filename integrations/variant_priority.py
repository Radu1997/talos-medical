def variant_priority(classification):
    if classification == "pathogenic":
        return 0
    if classification == "likely_pathogenic":
        return 1
    if classification == "vus":
        return 2
    return 3
