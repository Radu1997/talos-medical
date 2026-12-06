def validate_growth_request(request):
    if request.get("max_administered_therapies") != 2:
        return {"valid": False, "reason": "max_administered_therapies"}
    sigma = request.get("sigma")
    if not (isinstance(sigma, (int, float)) and 0 < sigma <= 0.5):
        return {"valid": False, "reason": "sigma"}
    provenance = request.get("provenance")
    if not (isinstance(provenance, str) and provenance != ""):
        return {"valid": False, "reason": "provenance"}
    return {"valid": True, "reason": "ok"}
