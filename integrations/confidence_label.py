def confidence_label(plddt):
    if plddt >= 90:
        return "high"
    if plddt >= 70:
        return "medium"
    return "low"
