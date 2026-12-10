"""Tissue-context and clinical-lab toxicology risk model.

This is a transparent risk model, not a validated toxicology simulation. Renal
risk uses CKD-EPI 2021 when age/sex are present; hepatic risk uses ULN ratios and
Hy's law. Tissue conductivity is not used.
"""
from __future__ import annotations

import math

ULN = {"alt_u_l": 40.0, "ast_u_l": 40.0, "bilirubin_mg_dl": 1.2, "creatinine_mg_dl": 1.1}



def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + " must be a finite number")
    return float(value)


def egfr_ckd_epi(creatinine_mg_dl, age_years, sex):
    if age_years is None or sex not in ("F", "M"):
        return None
    kappa = 0.7 if sex == "F" else 0.9
    alpha = -0.241 if sex == "F" else -0.302
    ratio = creatinine_mg_dl / kappa
    return 142.0 * min(ratio, 1.0) ** alpha * max(ratio, 1.0) ** -1.200 * 0.9938 ** age_years


def _liver_risk(labs):
    alt = labs.get("alt_u_l")
    ast = labs.get("ast_u_l")
    bilirubin = labs.get("bilirubin_mg_dl")
    if alt is None and ast is None and bilirubin is None:
        return {"risk": "unknown", "reason": "no hepatic labs"}
    alt_ratio = alt / ULN["alt_u_l"] if alt is not None else None
    ast_ratio = ast / ULN["ast_u_l"] if ast is not None else None
    bili_ratio = bilirubin / ULN["bilirubin_mg_dl"] if bilirubin is not None else None
    hys_law = alt_ratio is not None and bili_ratio is not None and alt_ratio >= 3 and bili_ratio >= 2
    if hys_law:
        risk = "high"
    elif (alt_ratio is not None and alt_ratio >= 3) or (bili_ratio is not None and bili_ratio >= 2):
        risk = "high"
    elif (alt_ratio is not None and alt_ratio >= 2) or (bili_ratio is not None and bili_ratio >= 1.5):
        risk = "moderate"
    else:
        risk = "low"
    return {"risk": risk, "alt_uln_ratio": alt_ratio, "ast_uln_ratio": ast_ratio,
            "bilirubin_uln_ratio": bili_ratio, "hys_law": hys_law,
            "basis": "ULN ratios and Hy's law"}


def _renal_risk(labs):
    creatinine = labs.get("creatinine_mg_dl")
    if creatinine is None:
        return {"risk": "unknown", "reason": "no creatinine"}
    egfr = egfr_ckd_epi(creatinine, labs.get("age_years"), labs.get("sex"))
    if egfr is None:
        risk = "moderate" if creatinine > ULN["creatinine_mg_dl"] else "low"
        basis = "creatinine only; age/sex absent"
    else:
        risk = "high" if egfr < 30 else "moderate" if egfr < 60 else "low"
        basis = "CKD-EPI 2021"
    return {"risk": risk, "creatinine_mg_dl": creatinine, "egfr_ml_min_1_73m2": egfr, "basis": basis}


def assess(labs, exposure=None):
    clean_labs = {}
    for key, value in (labs or {}).items():
        if key in ULN or key in ("age_years",):
            clean_labs[key] = _finite(value, key)
        elif key == "sex":
            if value not in ("F", "M"):
                raise ValueError("sex must be F or M")
            clean_labs[key] = value
    hepatic = _liver_risk(clean_labs)
    renal = _renal_risk(clean_labs)
    alerts = []
    if hepatic.get("hys_law"):
        alerts.append("Hy's law criteria met")
    if renal["risk"] == "high":
        alerts.append("eGFR below 30" if renal.get("egfr_ml_min_1_73m2") is not None else "creatinine markedly elevated")
    return {
        "clinical_release": False,
        "status": "risk_assessment_only",
        "organ_risks": {"hepatic": hepatic, "renal": renal},
        "alerts": alerts,
        "exposure": {"status": "unavailable" if exposure is None else "present",
                     "value": exposure},
        "evidence_basis": {
            "renal": "CKD-EPI 2021 when age/sex supplied",
            "hepatic": "ULN ratios and Hy's law",
        },
        "limitations": [
            "no PK/PD or organ exposure model",
            "risk is susceptibility, not predicted patient toxicity",
            "not validated against clinical cohorts",
        ],
    }
