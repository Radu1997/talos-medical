"""Normalized lab value model shared by every source adapter."""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class LabValue:
    subject_id: str
    code: str  # LOINC code
    display: str
    value: float
    unit: str
    effective_datetime: str = ""
    reference_low: float | None = None
    reference_high: float | None = None
    source: str = ""
    specimen: str = "blood"
    status: str = "final"


def _clean(value):
    return isinstance(value, str) and value != "" and value.strip() == value


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a number")
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return float(value)


def normalize_lab(subject_id, code, display, value, unit, **kwargs):
    """Validate and return a LabValue; raises ValueError on malformed input."""
    if not _clean(subject_id):
        raise ValueError("subject_id must be a clean non-empty string")
    if not _clean(code):
        raise ValueError("code must be a clean non-empty string")
    if not _clean(display):
        raise ValueError("display must be a clean non-empty string")
    numeric = _finite(value, "value")
    if not _clean(unit):
        raise ValueError("unit must be a clean non-empty string")
    lab = LabValue(subject_id=subject_id, code=code, display=display,
                   value=numeric, unit=unit, **kwargs)
    if lab.reference_low is not None:
        lab.reference_low = _finite(lab.reference_low, "reference_low")
    if lab.reference_high is not None:
        lab.reference_high = _finite(lab.reference_high, "reference_high")
    return lab
