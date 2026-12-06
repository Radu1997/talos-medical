def fold_result(case_id, plddt):
    status = "folded" if plddt >= 70 else "low_confidence"
    return {"case_id": case_id, "plddt": plddt, "status": status}
