"""One-compartment exposure and a tumor-exposure gate.

Computes plasma concentration-time profiles from declared reference PK
parameters, free drug fraction, a modelled tumor partition, and compares the
free tumor concentration with the predicted/measured IC50. This is a research
exposure model, not a patient-specific PBPK or TDM measurement.
"""
from __future__ import annotations

from onkorag.core.numbers import positive_number as _positive
import math

AUX_BSA_M2 = 1.7


def _fraction(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a number")
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(name + " must be in [0, 1]")
    return float(value)


def simulate_plasma(record, times_h):
    """Return plasma concentrations (mg/L) at times_h for a repeated regimen."""
    if not isinstance(record, dict):
        raise ValueError("record must be a dict")
    dose = _positive(record.get("dose_mg"), "dose_mg")
    interval = _positive(record.get("interval_h"), "interval_h")
    clearance = _positive(record.get("clearance_L_h"), "clearance_L_h")
    volume = _positive(record.get("vd_L"), "vd_L")
    bioavailability = _fraction(record.get("bioavailability"), "bioavailability")
    binding = _fraction(record.get("protein_binding"), "protein_binding")
    ka = _positive(record.get("ka_per_h", 1.0), "ka_per_h")
    doses = record.get("doses", 1)
    if isinstance(doses, bool) or not isinstance(doses, int) or doses < 1:
        raise ValueError("doses must be a positive integer")
    if not isinstance(times_h, list) or not times_h:
        raise ValueError("times_h must be a non-empty list")
    ke = clearance / volume
    if abs(ka - ke) < 1e-9:
        ka = ke * 1.0001
    concentrations = []
    for time in times_h:
        time = float(time)
        total = 0.0
        for index in range(doses):
            elapsed = time - index * interval
            if elapsed <= 0:
                continue
            total += (bioavailability * dose * ka / (volume * (ka - ke))
                      * (math.exp(-ke * elapsed) - math.exp(-ka * elapsed)))
        concentrations.append(max(0.0, total))
    return concentrations


def summarize_plasma(record, times_h):
    concentrations = simulate_plasma(record, times_h)
    cmax = max(concentrations)
    free_fraction = 1.0 - _fraction(record.get("protein_binding"), "protein_binding")
    return {
        "cmax_mg_L": cmax,
        "auc_tau_mg_h_L": _positive(record.get("dose_mg"), "dose_mg") * _fraction(
            record.get("bioavailability"), "bioavailability") / _positive(
            record.get("clearance_L_h"), "clearance_L_h"),
        "half_life_h": math.log(2.0) * _positive(record.get("vd_L"), "vd_L") / _positive(
            record.get("clearance_L_h"), "clearance_L_h"),
        "free_fraction": free_fraction,
    }


def tumor_exposure(plasma_cmax_mg_L, free_fraction, partition, molecular_weight=500.0):
    """Free tumor concentration (M) from plasma Cmax and a tissue partition."""
    plasma_cmax_mg_L = _positive(plasma_cmax_mg_L, "plasma_cmax_mg_L")
    free_fraction = _fraction(free_fraction, "free_fraction")
    partition = _positive(partition, "partition")
    molecular_weight = _positive(molecular_weight, "molecular_weight")
    return plasma_cmax_mg_L / molecular_weight * 1e-3 * free_fraction * partition


def exposure_gate(tumor_free_M, ic50_M, adequate_fold=10.0, marginal_fold=1.0):
    tumor_free_M = _positive(tumor_free_M, "tumor_free_M")
    ic50_M = _positive(ic50_M, "ic50_M")
    ratio = tumor_free_M / ic50_M
    if ratio >= adequate_fold:
        status = "adequate"
    elif ratio >= marginal_fold:
        status = "marginal"
    else:
        status = "insufficient"
    return {"status": status, "ratio": ratio, "actionable": status == "adequate"}
