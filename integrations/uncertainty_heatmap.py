def residue_uncertainty_bins(structure):
    coordinates = structure["coordinates"]
    bins = []
    high = 0
    medium = 0
    low = 0
    total = 0.0
    for coordinate in coordinates:
        plddt = coordinate["plddt"]
        residue = coordinate["residue"]
        if plddt >= 70.0:
            label = "high"
            high = high + 1
        elif plddt >= 50.0:
            label = "medium"
            medium = medium + 1
        else:
            label = "low"
            low = low + 1
        bins.append({"residue": residue, "bin": label})
        total = total + plddt
    mean_plddt = total / len(coordinates)
    summary = {"high": high, "medium": medium, "low": low, "mean_plddt": mean_plddt}
    return {"bins": bins, "summary": summary}
