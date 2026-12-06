def confidence_marker(patients):
    """Map confidence availability to string."""
    result = []
    for patient in patients:
        if patient["confidence_available"]:
            confidence = "available"
        else:
            confidence = "unavailable"
        result.append({"case_id": patient["case_id"], "confidence": confidence})
    return result
