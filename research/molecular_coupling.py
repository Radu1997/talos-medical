"""Pure module coupling molecular state to tumour behaviour.

PROVENANCE: every weight below is **authored, not fitted**. No coefficient here
was estimated from outcome data — this corpus assigns outcomes by
``sha256(case_id) % 3``, so a fit is impossible by construction. The weights
encode a design intention (pathogenicity dominates; stability and regulatory
signal refine it) and are named + recorded so a reader cannot mistake them for
learned parameters.
"""
from math import exp

COUPLING_PROVENANCE = {
    "status": "authored_weights_not_fitted",
    "weights": {"effect": 0.7, "stability": 0.2, "regulatory": 0.1,
                "deviation": 0.6, "burden": 0.4},
    "growth": {"base": 0.85, "per_burden": 0.9, "per_deviation": 0.3},
    "fitted_from": None,
    "note": "Outcomes in this corpus are hash-assigned; no fit is possible.",
}

W_EFFECT, W_STABILITY, W_REGULATORY = 0.7, 0.2, 0.1
W_DEVIATION, W_BURDEN = 0.6, 0.4
G_BASE, G_BURDEN, G_DEVIATION = 0.85, 0.9, 0.3


def molecular_effect(effect, stability, regulatory):
    """Return weighted effect clipped to [0,1]."""
    if type(effect) is not float or not (0.0 <= effect <= 1.0):
        raise ValueError("effect must be a float in [0,1]")
    if type(stability) is not float or not (0.0 <= stability <= 1.0):
        raise ValueError("stability must be a float in [0,1]")
    if type(regulatory) is not float or not (0.0 <= regulatory <= 1.0):
        raise ValueError("regulatory must be a float in [0,1]")
    result = W_EFFECT * effect + W_STABILITY * stability + W_REGULATORY * regulatory
    if result < 0.0:
        result = 0.0
    elif result > 1.0:
        result = 1.0
    return result


def molecular_burden(effects):
    """Return combined burden from a list of effects."""
    if type(effects) is not list:
        raise ValueError("effects must be a list")
    for e in effects:
        if type(e) is not float or not (0.0 <= e <= 1.0):
            raise ValueError("each effect must be a float in [0,1]")
    if not effects:
        return 0.0
    product = 1.0
    for e in effects:
        product *= (1.0 - e)
    burden = 1.0 - product
    if burden < 0.0:
        burden = 0.0
    elif burden > 1.0:
        burden = 1.0
    return burden


def outcome_probability(deviation, burden, steepness, midpoint, offset):
    """Return probability based on deviation and burden."""
    if type(deviation) is not float or not (0.0 <= deviation <= 1.0):
        raise ValueError("deviation must be a float in [0,1]")
    if type(burden) is not float or not (0.0 <= burden <= 1.0):
        raise ValueError("burden must be a float in [0,1]")
    if type(steepness) not in (int, float) or steepness <= 0:
        raise ValueError("steepness must be numeric and > 0")
    for val in (midpoint, offset):
        if type(val) not in (int, float):
            raise ValueError("midpoint and offset must be finite numeric values")
        if type(val) is float:
            if val != val or val in (float('inf'), float('-inf')):
                raise ValueError("midpoint and offset must be finite numeric values")
    linear = W_DEVIATION * deviation + W_BURDEN * burden - midpoint
    exponent = steepness * linear + offset
    return 1.0 / (1.0 + exp(-exponent))


def growth_factor(burden, deviation):
    """Return growth factor based on burden and deviation."""
    if type(burden) is not float or not (0.0 <= burden <= 1.0):
        raise ValueError("burden must be a float in [0,1]")
    if type(deviation) is not float or not (0.0 <= deviation <= 1.0):
        raise ValueError("deviation must be a float in [0,1]")
    result = G_BASE + G_BURDEN * burden + G_DEVIATION * deviation
    if result < 0.5:
        result = 0.5
    elif result > 1.6:
        result = 1.6
    return result
