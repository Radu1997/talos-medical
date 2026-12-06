import re


def _is_finite_number(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    try:
        if value != value:
            return False
        if value >= float("inf"):
            return False
        if value <= -float("inf"):
            return False
    except Exception:
        return False
    return True


def _is_nonempty_string(value):
    if not isinstance(value, str):
        return False
    if value.strip() == "":
        return False
    return True


def _is_https_url(value):
    if not isinstance(value, str):
        return False
    if not value.startswith("https://"):
        return False
    if len(value) <= len("https://"):
        return False
    return True


def _contains(value, needle):
    if not isinstance(value, str):
        return False
    return needle in value.lower()


def _check_bounds(bounds, errors):
    if not isinstance(bounds, list):
        errors.append("bounds must be a list")
        return None
    if len(bounds) != 2:
        errors.append("bounds must contain exactly two values")
        return None
    lower = bounds[0]
    upper = bounds[1]
    if not _is_finite_number(lower):
        errors.append("bounds lower must be a finite number")
        return None
    if not _is_finite_number(upper):
        errors.append("bounds upper must be a finite number")
        return None
    if lower > upper:
        errors.append("bounds lower must be <= upper")
        return None
    return (lower, upper)


def _check_survival(rule, errors):
    field = rule.get("field")
    if not _contains(field, "survival"):
        return
    unit = rule.get("unit")
    if unit != "probability":
        errors.append("survival field requires unit probability")
    bounds = rule.get("bounds")
    if isinstance(bounds, list) and len(bounds) == 2:
        lower = bounds[0]
        upper = bounds[1]
        if _is_finite_number(lower) and _is_finite_number(upper):
            if lower < 0 or upper > 1:
                errors.append("survival bounds must be within [0,1]")
    horizon = rule.get("horizon_months")
    if not _is_finite_number(horizon):
        errors.append("survival field requires positive finite horizon_months")
    elif horizon <= 0:
        errors.append("survival field requires positive finite horizon_months")


def _check_hemoglobin(rule, errors):
    field = rule.get("field")
    if not _contains(field, "hemoglobin"):
        return
    unit = rule.get("unit")
    if unit not in ("g/dL", "g/L"):
        errors.append("hemoglobin unit must be g/dL or g/L")
    if unit == "ml":
        errors.append("hemoglobin unit must not be ml")


def _check_kind(rule, errors):
    kind = rule.get("kind")
    if kind not in (
        "empirical_association",
        "mechanistic_constraint",
        "simulation_assumption",
    ):
        errors.append("kind is invalid")
        return
    causal = rule.get("causal")
    if kind == "empirical_association":
        if causal is True:
            errors.append("empirical_association must not have causal=True")
        if not _is_https_url(rule.get("source_url")):
            errors.append("empirical_association requires https source_url")
        if not _is_nonempty_string(rule.get("source_passage")):
            errors.append("empirical_association requires nonempty source_passage")
    if kind == "mechanistic_constraint":
        if not _is_https_url(rule.get("source_url")):
            errors.append("mechanistic_constraint requires https source_url")
        if not _is_nonempty_string(rule.get("source_passage")):
            errors.append("mechanistic_constraint requires nonempty source_passage")
    if kind == "simulation_assumption":
        provenance = rule.get("provenance")
        if provenance != "synthetic":
            errors.append("simulation_assumption requires provenance synthetic")
        if causal is True:
            errors.append("simulation_assumption must not have causal=True")


def validate_rule(rule):
    errors = []
    if not isinstance(rule, dict):
        return {"valid": False, "errors": ["rule must be a dictionary"]}

    required = [
        "id",
        "field",
        "unit",
        "population",
        "provenance",
        "source_url",
        "source_passage",
        "reviewed_on",
        "bounds",
        "kind",
    ]
    for name in required:
        if name not in rule:
            errors.append("missing required field: " + name)

    for name in ("id", "field", "unit", "provenance", "reviewed_on"):
        if name in rule and not _is_nonempty_string(rule.get(name)):
            errors.append(name + " must be a nonempty string")

    if "population" in rule:
        if rule.get("population") != "breast":
            errors.append("population must equal breast")

    if "bounds" in rule:
        _check_bounds(rule.get("bounds"), errors)

    if "kind" in rule:
        _check_kind(rule, errors)

    if "field" in rule:
        _check_survival(rule, errors)
        _check_hemoglobin(rule, errors)

    return {"valid": len(errors) == 0, "errors": errors}
