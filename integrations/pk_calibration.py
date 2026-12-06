"""Calibrate the one-compartment model to published concentrations and use
cellular potency with active metabolites.

Calibration factor = reference Cmax / model Cmax. The factor corrects systematic
under- or over-prediction of the declared PK parameters for a drug.
"""
from __future__ import annotations

from onkorag.core.numbers import positive_number as _positive
import math


def calibration_factor(model_cmax_mg_L, reference_cmax_mg_L):
    model = _positive(model_cmax_mg_L, "model_cmax_mg_L")
    reference = _positive(reference_cmax_mg_L, "reference_cmax_mg_L")
    return reference / model


def apply_calibration(model_cmax_mg_L, factor):
    return _positive(model_cmax_mg_L, "model_cmax_mg_L") * _positive(factor, "factor")


def effective_ic50_M(parent_ic50_M, metabolites=None):
    """Potency-weighted IC50 when active metabolites contribute.

    metabolites: [{"fraction": f, "potency": p}] where p is relative potency to
    the parent (1 = equipotent). Effective IC50 = parent_IC50 / (1 + Σ f·(p−1)).
    """
    parent = _positive(parent_ic50_M, "parent_ic50_M")
    if not metabolites:
        return parent
    if not isinstance(metabolites, list):
        raise ValueError("metabolites must be a list")
    boost = 0.0
    for item in metabolites:
        if not isinstance(item, dict):
            raise ValueError("each metabolite must be a dict")
        fraction = item.get("fraction")
        potency = item.get("potency")
        if isinstance(fraction, bool) or not isinstance(fraction, (int, float)):
            raise ValueError("metabolite fraction must be a number")
        if isinstance(potency, bool) or not isinstance(potency, (int, float)):
            raise ValueError("metabolite potency must be a number")
        if not math.isfinite(fraction) or not 0 <= fraction <= 1:
            raise ValueError("metabolite fraction must be in [0, 1]")
        if not math.isfinite(potency) or potency <= 0:
            raise ValueError("metabolite potency must be positive")
        boost += float(fraction) * (float(potency) - 1.0)
    effective = parent / (1.0 + boost)
    if effective <= 0:
        raise ValueError("effective IC50 must be positive")
    return effective
