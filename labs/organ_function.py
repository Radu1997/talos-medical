"""Organ-function summary derived from normalized labs.

Feeds the exposure/PK (dose adjustment) and toxicity (hepatic/myelotoxicity)
layers. Values are research heuristics, not clinical recommendations.
"""
from __future__ import annotations


def eGFR_cockcroft_gault(creatinine_mg_dl, age, weight_kg, sex):
    """Cockcroft-Gault creatinine clearance (mL/min)."""
    if not (isinstance(creatinine_mg_dl, (int, float)) and creatinine_mg_dl > 0):
        raise ValueError("creatinine_mg_dl must be a positive number")
    if not (isinstance(age, (int, float)) and 18 <= age <= 120):
        raise ValueError("age must be between 18 and 120")
    if not (isinstance(weight_kg, (int, float)) and 20 <= weight_kg <= 300):
        raise ValueError("weight_kg must be between 20 and 300")
    if sex not in ("male", "female"):
        raise ValueError("sex must be 'male' or 'female'")
    value = ((140.0 - float(age)) * float(weight_kg)) / (72.0 * float(creatinine_mg_dl))
    if sex == "female":
        value *= 0.85
    return round(value, 1)


def _latest(labs, key):
    matches = [lab for lab in labs if lab.code == key]
    if not matches:
        return None
    return max(matches, key=lambda lab: lab.effective_datetime or "")


def organ_function(labs, age=None, weight_kg=None, sex=None):
    """Return renal/hepatic/myeloid flags plus raw lab values."""
    creatinine = _latest(labs, "2160-0")
    bilirubin = _latest(labs, "1975-2")
    alt = _latest(labs, "1742-6")
    ast = _latest(labs, "1920-8")
    anc = _latest(labs, "26499-4")
    platelets = _latest(labs, "777-3")
    ldh = _latest(labs, "2532-0")

    renal = {"creatinine_mg_dl": creatinine.value if creatinine else None,
             "egfr_ml_min": None, "status": "unknown"}
    if creatinine is not None and age is not None and weight_kg is not None and sex is not None:
        renal["egfr_ml_min"] = eGFR_cockcroft_gault(creatinine.value, age, weight_kg, sex)
        renal["status"] = ("impaired" if renal["egfr_ml_min"] < 60 else
                           "reduced" if renal["egfr_ml_min"] < 90 else "normal")

    hepatic = {"bilirubin_mg_dl": bilirubin.value if bilirubin else None,
               "alt_u_l": alt.value if alt else None, "ast_u_l": ast.value if ast else None,
               "status": "unknown"}
    if bilirubin is not None or alt is not None or ast is not None:
        high = ((bilirubin is not None and bilirubin.value > 1.2)
                or (alt is not None and alt.value > 55.0)
                or (ast is not None and ast.value > 40.0))
        hepatic["status"] = "elevated" if high else "normal"

    myeloid = {"anc_k_ul": anc.value if anc else None,
               "platelets_k_ul": platelets.value if platelets else None, "status": "unknown"}
    if anc is not None or platelets is not None:
        low = ((anc is not None and anc.value < 1.5) or (platelets is not None and platelets.value < 100.0))
        myeloid["status"] = "suppressed" if low else "normal"

    return {"renal": renal, "hepatic": hepatic, "myeloid": myeloid,
            "ldh_u_l": ldh.value if ldh else None,
            "scope": "research_heuristics; not a clinical assessment"}
