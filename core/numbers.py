"""Numeric input contracts shared by cohort and assay calculations."""

import math


def finite_number(value, name):
    """Accept finite Python integers and floats, excluding booleans."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + " must be a finite number")
    return float(value)


def positive_number(value, name):
    """Accept strictly positive finite numbers, retaining field-specific diagnostics."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a number")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(name + " must be finite and greater than zero")
    return float(value)
