def evidence_stage(docking, assay, control_valid, selectivity, admet):
    if isinstance(docking, bool) is False:
        raise ValueError("docking must be bool")
    if isinstance(assay, bool) is False:
        raise ValueError("assay must be bool")
    if isinstance(control_valid, bool) is False:
        raise ValueError("control_valid must be bool")
    if isinstance(selectivity, bool) is False:
        raise ValueError("selectivity must be bool")
    if isinstance(admet, bool) is False:
        raise ValueError("admet must be bool")
    if docking is False:
        return "no_docking"
    if control_valid is False:
        return "invalid_control"
    if assay is False:
        return "hypothesis_only"
    if selectivity is False:
        return "binding_without_selectivity"
    if admet is False:
        return "candidate_without_admet"
    return "development_candidate"