def coverage_summary(patients):
    counts = {
        "completed": 0,
        "folding": 0,
        "mapping_ready": 0,
        "failed": 0,
        "evidence_unavailable": 0,
        "no_protein_altering_variant": 0,
    }
    for patient in patients:
        status_name = patient["status"]
        if status_name in counts:
            counts[status_name] += 1
    total = len(patients)
    coverage_rate = 0.0
    if total:
        coverage_rate = counts["completed"] / total
    return {
        "completed": counts["completed"],
        "folding": counts["folding"],
        "mapping_ready": counts["mapping_ready"],
        "failed": counts["failed"],
        "evidence_unavailable": counts["evidence_unavailable"],
        "no_protein_altering_variant": counts["no_protein_altering_variant"],
        "total": total,
        "coverage_rate": coverage_rate,
    }
