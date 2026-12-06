def uncertainty_band(plddt_values):
    return {
        "mean": sum(plddt_values) / len(plddt_values),
        "min": min(plddt_values),
        "max": max(plddt_values),
    }
