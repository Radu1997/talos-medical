"""Fail-closed selection of reviewed molecular-state research rules."""


def summarize_applicable_rules(catalog, context):
    if not isinstance(catalog, dict) or not isinstance(context, dict):
        raise TypeError("catalog and context must be dicts")
    result = {
        "status": "not_applicable",
        "applicable": [],
        "constraints": [],
        "skipped": [],
        "observed": False,
        "patient_specific": False,
        "causal_claim": False,
    }
    if context.get("synthetic") is not True:
        return result
    rules = catalog.get("rules")
    features = context.get("features")
    if not isinstance(rules, list) or not isinstance(features, list):
        raise TypeError("rules and context features must be lists")
    if not all(isinstance(feature, str) for feature in features):
        raise TypeError("context features must be strings")
    result["status"] = "ready"
    for rule in rules:
        if not isinstance(rule, dict):
            raise TypeError("rules must be dicts")
        copied = rule.copy()
        status = copied.get("status")
        if status == "constraint_only":
            result["constraints"].append(copied)
            continue
        if status != "executable_synthetic_only":
            copied["reason"] = "unsupported_status"
            result["skipped"].append(copied)
            continue
        required = copied.get("required_context", [])
        if not isinstance(required, list) or not all(isinstance(value, str) for value in required):
            raise TypeError("required_context must contain strings")
        if all(value in features for value in required):
            result["applicable"].append(copied)
        else:
            copied["reason"] = "missing_context"
            result["skipped"].append(copied)
    return result
