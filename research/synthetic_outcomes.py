"""Compute deviation and adverse-outcome labels for synthetic cohort experiments."""
from math import exp

def deviation_components(base, candidate):
    # Validate burden_mm and dose_mg are positive finite numbers
    for value in (base["burden_mm"], candidate["burden_mm"], base["dose_mg"], candidate["dose_mg"]):
        if not isinstance(value, (int, float)) or value != value or value <= 0 or value == float('inf') or value == float('-inf'):
            raise ValueError("burden_mm and dose_mg must be positive finite numbers")
    # Compute deviation components
    age = min(abs(candidate["age"] - base["age"]) / 25.0, 1.0)
    grade = min(abs(candidate["grade"] - base["grade"]) / 2.0, 1.0)
    stage = min(abs(candidate["stage"] - base["stage"]) / 2.0, 1.0)
    ecog = min(abs(candidate["ecog"] - base["ecog"]) / 4.0, 1.0)
    # Natural log ratio for burden using binary search with exp
    ratio_burden = candidate["burden_mm"] / base["burden_mm"]
    lower = -100.0
    upper = 100.0
    for _ in range(100):
        mid = (lower + upper) / 2.0
        if exp(mid) < ratio_burden:
            lower = mid
        else:
            upper = mid
    ln_burden = (lower + upper) / 2.0
    burden = min(abs(ln_burden) / 1.2, 1.0)
    # Natural log ratio for dose
    ratio_dose = candidate["dose_mg"] / base["dose_mg"]
    lower = -100.0
    upper = 100.0
    for _ in range(100):
        mid = (lower + upper) / 2.0
        if exp(mid) < ratio_dose:
            lower = mid
        else:
            upper = mid
    ln_dose = (lower + upper) / 2.0
    dose = min(abs(ln_dose) / 0.8, 1.0)
    drug = 1.0 if candidate["drug"] != base["drug"] else 0.0
    schedule = 1.0 if candidate["schedule"] != base["schedule"] else 0.0
    return {
        "age": float(age),
        "grade": float(grade),
        "stage": float(stage),
        "burden": float(burden),
        "ecog": float(ecog),
        "dose": float(dose),
        "drug": drug,
        "schedule": schedule
    }

def deviation_score(components):
    required_keys = {"age", "grade", "stage", "burden", "ecog", "dose", "drug", "schedule"}
    if not isinstance(components, dict) or set(components.keys()) != required_keys:
        raise ValueError("components must have exactly keys: age, grade, stage, burden, ecog, dose, drug, schedule")
    for key in required_keys:
        value = components[key]
        if not isinstance(value, (int, float)) or value != value or not (0.0 <= value <= 1.0):
            raise ValueError(f"component {key} must be a number in [0,1]")
    score = (
        0.10 * components["age"] +
        0.13 * components["grade"] +
        0.18 * components["stage"] +
        0.14 * components["burden"] +
        0.10 * components["ecog"] +
        0.15 * components["dose"] +
        0.12 * components["drug"] +
        0.08 * components["schedule"]
    )
    return float(score)

def adverse_probability(deviation, steepness, midpoint, offset):
    for arg in (deviation, steepness, midpoint, offset):
        if not isinstance(arg, (int, float)) or arg != arg or arg == float('inf') or arg == float('-inf'):
            raise ValueError("all arguments must be finite numbers")
    if not (0.0 <= deviation <= 1.0):
        raise ValueError("deviation must be in [0,1]")
    if steepness <= 0:
        raise ValueError("steepness must be greater than 0")
    return 1.0 / (1.0 + exp(-(steepness * (deviation - midpoint) + offset)))

def classify_outcome(probability, draw):
    if (isinstance(probability, bool) or not isinstance(probability, (int, float)) or
        probability != probability or not (0.0 <= probability <= 1.0)):
        raise ValueError("probability must be a non-boolean number in [0,1]")
    if (isinstance(draw, bool) or not isinstance(draw, (int, float)) or
        draw != draw or not (0.0 <= draw <= 1.0)):
        raise ValueError("draw must be a non-boolean number in [0,1]")
    return 'adverse' if draw < probability else 'favourable'
