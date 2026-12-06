"""Prespecified CellGemma feature arithmetic on the fixed decoder axis."""
from __future__ import annotations

import numpy as np

AXIS_GENES = 19720


def mean_absolute_residual(predicted, baseline):
    predicted = np.asarray(predicted, dtype=np.float64)
    baseline = np.asarray(baseline, dtype=np.float64)
    if predicted.shape != (AXIS_GENES,) or baseline.shape != (AXIS_GENES,):
        raise ValueError(f"Expected the fixed {AXIS_GENES}-gene decoder axis")
    if not np.isfinite(predicted).all() or not np.isfinite(baseline).all():
        raise ValueError("Nonfinite expression vector")
    return float(np.mean(np.abs(predicted - baseline)))
