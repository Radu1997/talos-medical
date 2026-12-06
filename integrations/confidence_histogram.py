def confidence_histogram(bins):
    high = 0
    medium = 0
    low = 0
    low_residues = []
    for entry in bins:
        residue = entry["residue"]
        bin_value = entry["bin"]
        if bin_value == "high":
            high += 1
        elif bin_value == "medium":
            medium += 1
        elif bin_value == "low":
            low += 1
            low_residues.append(residue)
    total = len(bins)
    return {
        "high": high,
        "medium": medium,
        "low": low,
        "total": total,
        "low_residues": low_residues,
    }
