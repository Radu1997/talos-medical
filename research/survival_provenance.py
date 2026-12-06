def validate_survival(survival):
    probability = survival.get("probability")
    horizon = survival.get("horizon")
    provenance = survival.get("provenance")
    if isinstance(probability, bool) or not isinstance(probability, (int, float)) or not (probability >= 0 and probability <= 1):
        return {"valid": False, "reason": "probability"}
    if not isinstance(horizon, str) or horizon == "":
        return {"valid": False, "reason": "horizon"}
    if not isinstance(provenance, str) or provenance == "":
        return {"valid": False, "reason": "provenance"}
    return {"valid": True, "reason": "ok"}
