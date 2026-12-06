"""Fit two-step covalent kinetics from measured k_obs versus inhibitor data.

Model: k_obs = k_inact * [I] / (K_I + [I]). The fit returns the kinetic
parameters and their kinetic efficiency. It is the analysis step that turns a
wet-lab progress-curve experiment into a measured potency label.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import least_squares


def _series(values, name):
    if not isinstance(values, list) or not values:
        raise ValueError(name + " must be a non-empty list")
    output = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(name + " must contain numbers")
        if not math.isfinite(value) or value <= 0:
            raise ValueError(name + " must contain positive finite numbers")
        output.append(float(value))
    return output


def fit_two_step(concentrations_M, k_obs_s):
    """Return {ki_M, k_inact_s, efficiency_M^-1_s^-1, r2, n} or raise ValueError."""
    concentrations = _series(concentrations_M, "concentrations_M")
    rates = _series(k_obs_s, "k_obs_s")
    if len(concentrations) != len(rates):
        raise ValueError("concentrations and k_obs must have equal length")
    if len(concentrations) < 3:
        raise ValueError("at least three concentrations are required")

    x = np.array(concentrations, dtype=float)
    y = np.array(rates, dtype=float)

    def residual(params):
        ki = 10.0 ** params[0]
        kinact = 10.0 ** params[1]
        return kinact * x / (ki + x) - y

    start = [math.log10(max(x) / 10.0), math.log10(max(y) * 2.0)]
    bounds = ([-12.0, -10.0], [-3.0, 1.0])
    result = least_squares(residual, start, bounds=bounds, max_nfev=5000)
    if not result.success:
        raise ValueError("kinetic fit did not converge")
    ki = 10.0 ** result.x[0]
    kinact = 10.0 ** result.x[1]
    fitted = kinact * x / (ki + x)
    ss_res = float(np.sum((y - fitted) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
    return {
        "status": "measured",
        "ki_M": float(ki),
        "k_inact_s": float(kinact),
        "efficiency_M^-1_s^-1": float(kinact / ki),
        "r2": r2,
        "n": len(concentrations),
        "method": "two_step_least_squares",
        "scope": "measured kinetics from supplied k_obs data",
    }


def read_assay_csv(path):
    """Read a CSV with header inhibitor_M,k_obs_s and return both lists."""
    from pathlib import Path

    text = Path(path).read_text(encoding="utf-8").strip().splitlines()
    if len(text) < 4:
        raise ValueError("assay CSV needs a header and at least three rows")
    header = [part.strip().lower() for part in text[0].split(",")]
    if header[:2] != ["inhibitor_m", "k_obs_s"]:
        raise ValueError("assay CSV header must be inhibitor_M,k_obs_s")
    concentrations = []
    rates = []
    for line in text[1:]:
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            continue
        concentrations.append(float(parts[0]))
        rates.append(float(parts[1]))
    return concentrations, rates
