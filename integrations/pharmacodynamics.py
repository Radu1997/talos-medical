"""Pharmacodynamics: occupancy, pathway response, combinations, resistance."""
from onkorag.core.numbers import finite_number as _number


def _nonnegative(value, name):
    value = _number(value, name)
    if value < 0.0:
        raise ValueError(name + " must be non-negative")
    return value


def _positive(value, name):
    value = _number(value, name)
    if value <= 0.0:
        raise ValueError(name + " must be positive")
    return value


def _unit(value, name):
    value = _number(value, name)
    if not 0.0 <= value <= 1.0:
        raise ValueError(name + " must be in [0, 1]")
    return value


def hill_occupancy(concentration_M, ic50_M, hill=1.0):
    concentration = _nonnegative(concentration_M, "concentration_M")
    ic50 = _positive(ic50_M, "ic50_M")
    slope = _positive(hill, "hill")
    if concentration == 0.0:
        return 0.0
    occupancy = 1.0 / (1.0 + (ic50 / concentration) ** slope)
    return min(1.0, max(0.0, occupancy))


def pathway_response(occupancy, max_effect=1.0, ec50=0.5, hill=1.0, feedback=0.0):
    occupancy = _unit(occupancy, "occupancy")
    maximum = _positive(max_effect, "max_effect")
    midpoint = _positive(ec50, "ec50")
    if midpoint >= 1.0:
        raise ValueError("ec50 must be in (0, 1)")
    slope = _positive(hill, "hill")
    attenuation = _unit(feedback, "feedback")
    base = maximum * (occupancy ** slope) / ((midpoint ** slope) + (occupancy ** slope))
    return base * (1.0 - attenuation)


def bliss_combination(effects):
    if not isinstance(effects, list) or not effects:
        raise ValueError("effects must be a non-empty list")
    product = 1.0
    for effect in effects:
        product *= (1.0 - _unit(effect, "effect"))
    return 1.0 - product


def resistance_response(response, resistant_fraction):
    response = _nonnegative(response, "response")
    fraction = _unit(resistant_fraction, "resistant_fraction")
    return response * (1.0 - fraction)
