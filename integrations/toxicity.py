"""Summarize research toxicity indicators and normal-tissue margins."""
import math


def _validate_finite_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a finite number")
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return True


def _validate_finite_positive(value, name):
    _validate_finite_number(value, name)
    if value <= 0:
        raise ValueError(name + " must be positive")
    return True


def _validate_score_dict(value, name):
    if not isinstance(value, dict):
        raise ValueError(name + " must be a dict")
    if "score" not in value:
        raise ValueError(name + " must contain a score")
    score = value["score"]
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        raise ValueError(name + " score must be a finite number")
    if not math.isfinite(score):
        raise ValueError(name + " score must be finite")
    if score < 0.0 or score > 1.0:
        raise ValueError(name + " score must be between 0 and 1")
    return score


def herg_risk(logp, molecular_weight, basic_amine):
    _validate_finite_number(logp, "logp")
    _validate_finite_positive(molecular_weight, "molecular_weight")
    if not isinstance(basic_amine, bool):
        raise ValueError("basic_amine must be a bool")
    score = 0.10 * logp + (0.20 if basic_amine else 0.0) + (0.10 if molecular_weight > 500 else 0.0)
    if score < 0.0:
        score = 0.0
    elif score > 1.0:
        score = 1.0
    band = "high" if score >= 0.6 else "moderate" if score >= 0.3 else "low"
    return {"score": score, "band": band, "method": "declared_heuristic"}


def dili_risk(daily_dose_mg, logp, reactive_alert):
    _validate_finite_positive(daily_dose_mg, "daily_dose_mg")
    _validate_finite_number(logp, "logp")
    if not isinstance(reactive_alert, bool):
        raise ValueError("reactive_alert must be a bool")
    logp_effect = logp - 3.0
    if logp_effect < 0.0:
        logp_effect = 0.0
    score = 0.2 * daily_dose_mg / 100.0 + logp_effect * 0.1 + (0.3 if reactive_alert else 0.0)
    if score > 1.0:
        score = 1.0
    band = "high" if score >= 0.6 else "moderate" if score >= 0.3 else "low"
    return {"score": score, "band": band, "method": "declared_heuristic"}


def ames_risk(alerts):
    if not isinstance(alerts, list):
        raise ValueError("alerts must be a list")
    count = 0
    for alert in alerts:
        if not isinstance(alert, str):
            raise ValueError("alerts must contain strings")
        stripped = alert.strip()
        if stripped == "":
            raise ValueError("alerts must contain non-empty strings")
        if stripped != alert:
            raise ValueError("alerts must contain clean strings")
        count += 1
    score = 1.0 - 0.5 ** count
    if score > 1.0:
        score = 1.0
    band = "high" if score >= 0.75 else "moderate" if score >= 0.4 else "low"
    return {"score": score, "alerts": count, "band": band, "method": "declared_heuristic"}


def normal_tissue_margin(target_ic50_M, off_target_ic50_M):
    _validate_finite_positive(target_ic50_M, "target_ic50_M")
    _validate_finite_positive(off_target_ic50_M, "off_target_ic50_M")
    return {"ratio": off_target_ic50_M / target_ic50_M, "method": "ratio"}


def toxicity_summary(herg, dili, ames):
    herg_score = _validate_score_dict(herg, "herg")
    dili_score = _validate_score_dict(dili, "dili")
    ames_score = _validate_score_dict(ames, "ames")
    max_score = herg_score
    if dili_score > max_score:
        max_score = dili_score
    if ames_score > max_score:
        max_score = ames_score
    return {"herg": herg_score, "dili": dili_score, "ames": ames_score, "max_score": max_score, "method": "declared_heuristic"}
