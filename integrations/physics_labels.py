"""Physics-derived covalent kinetic labels.

A label records how a barrier was produced (method, level, software, solvation)
and converts it to an inactivation rate with transition-state theory. It is
physics-derived, never measured, and carries its own convergence and uncertainty
metadata.
"""
from onkorag.core.numbers import positive_number as _positive
import math

KB = 1.380649e-23
H = 6.62607015e-34
R = 8.314462618
KCAL_TO_J = 4184.0
METHODS = ("xtb", "dft", "qm_mm")


def _clean(value):
    return isinstance(value, str) and value != "" and value.strip() == value


def tst_rate(barrier_kcal, temperature_K):
    """Transition-state-theory rate constant (1/s)."""
    barrier_kcal = _positive(barrier_kcal, "barrier_kcal")
    temperature_K = _positive(temperature_K, "temperature_K")
    return (KB * temperature_K / H) * math.exp(-barrier_kcal * KCAL_TO_J / (R * temperature_K))


def build_physics_label(record):
    """Return a validated physics-derived label or raise ValueError."""
    if not isinstance(record, dict):
        raise ValueError("record must be a dict")
    for key in ("method", "level", "software", "version", "solvation"):
        if not _clean(record.get(key)):
            raise ValueError(key + " must be a clean non-empty string")
    if record["method"] not in METHODS:
        raise ValueError("method must be one of xtb, dft, qm_mm")
    barrier = _positive(record.get("barrier_kcal"), "barrier_kcal")
    temperature = _positive(record.get("temperature_K"), "temperature_K")
    uncertainty = _positive(record.get("uncertainty_kcal"), "uncertainty_kcal")
    if record.get("converged") is not True:
        raise ValueError("converged must be exactly True")
    if "ki_M" in record and record["ki_M"] is not None:
        ki = _positive(record["ki_M"], "ki_M")
    else:
        ki = None
    if "k_inact_s" in record and record["k_inact_s"] is not None:
        rate = _positive(record["k_inact_s"], "k_inact_s")
    else:
        rate = tst_rate(barrier, temperature)
    return {
        "status": "physics",
        "provenance": "physics_derived",
        "method": record["method"],
        "level": record["level"],
        "software": record["software"],
        "version": record["version"],
        "solvation": record["solvation"],
        "barrier_kcal": barrier,
        "temperature_K": temperature,
        "k_inact_s": rate,
        "ki_M": ki,
        "efficiency_M^-1_s^-1": (rate / ki) if ki is not None else None,
        "uncertainty": {"barrier_kcal": uncertainty},
        "converged": True,
        "scope": "physics_derived; not a measurement",
    }
