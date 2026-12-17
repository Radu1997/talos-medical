"""Declared PK/PD, TMDD and LNP/mRNA helpers for the hybrid vaccine model.

These are research models with explicit assumptions. They are not a PBPK
model, not patient-specific, and not a substitute for measured exposure.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from onkorag.integrations.exposure import simulate_two_compartment, tumor_exposure

ROOT = Path(__file__).resolve().parents[3]
PK = ROOT / "data/covalent-pipeline/pk-parameters.json"
TDM = ROOT / "data/covalent-pipeline/tdm-reference.json"
CELL = ROOT / "data/covalent-pipeline/cellular-ic50.json"
OFFSETS = [0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 12.0, 24.0]
PARTITION = 0.5


def load_pk(drug):
    record = json.loads(PK.read_text())["drugs"][drug]
    return record


def load_tdm(drug):
    return json.loads(TDM.read_text())["drugs"].get(drug)


def load_cell(drug):
    return json.loads(CELL.read_text())["drugs"].get(drug)


def steady_state_times(record):
    start = (int(record["doses"]) - 1) * float(record["interval_h"])
    return [start + offset for offset in OFFSETS]


def calibrated_profile(record, reference_cmax):
    times = steady_state_times(record)
    model = simulate_two_compartment(record, times)
    model_cmax = max(model)
    factor = float(reference_cmax) / model_cmax if model_cmax > 0 else 1.0
    return {"times_h": times, "model_mg_L": model,
            "calibrated_mg_L": [value * factor for value in model],
            "calibration_factor": factor, "cmax_mg_L": max(model) * factor}


def profile_for_dose(record, dose_mg, reference_cmax=None):
    local = dict(record)
    local["dose_mg"] = float(dose_mg)
    if reference_cmax is None:
        return {"times_h": steady_state_times(local),
                "mg_L": simulate_two_compartment(local, steady_state_times(local))}
    calibrated = calibrated_profile(local, reference_cmax)
    return {"times_h": calibrated["times_h"], "mg_L": calibrated["calibrated_mg_L"],
            "calibration_factor": calibrated["calibration_factor"]}


def free_tumor_profile(plasma_mg_L, record, partition=PARTITION):
    free_fraction = 1.0 - float(record["protein_binding"])
    molecular_weight = float(record["molecular_weight"])
    return [float(plasma_mg_L_i) / molecular_weight * 1e-3 * free_fraction * partition
            for plasma_mg_L_i in plasma_mg_L]


def occupancy(concentration_M, ic50_M):
    concentration_M = max(0.0, float(concentration_M))
    ic50_M = max(1e-30, float(ic50_M))
    return concentration_M / (concentration_M + ic50_M)


def safe_dose_for_occupancy(record, ic50_M, target_occupancy, reference_cmax, partition=PARTITION):
    standard_dose = float(record["dose_mg"])
    standard = profile_for_dose(record, standard_dose, reference_cmax)
    free_standard = free_tumor_profile(standard["mg_L"], record, partition)
    target_free = float(ic50_M) * float(target_occupancy) / max(1e-12, 1.0 - float(target_occupancy))
    dose = standard_dose * target_free / max(free_standard) if max(free_standard) > 0 else None
    return {"standard_dose_mg": standard_dose,
            "standard_free_tumor_cmax_M": max(free_standard),
            "target_free_tumor_M": target_free,
            "safe_dose_mg": dose,
            "safe_dose_is_extrapolated": dose is not None and (dose > 2 * standard_dose or dose <= 0)}


def tmdd_occupancy(profile_M, times_h, kd_M, kon=1.0e6, kint=0.05, kdeg=0.01, R0=1.0):
    """Small optional TMDD ODE; target density is normalized to 1."""
    ksyn = kdeg * R0
    koff = kon * max(kd_M, 1e-30)
    R = R0
    RC = 0.0
    out = []
    for index in range(len(times_h) - 1):
        t0, t1 = times_h[index], times_h[index + 1]
        c = max(0.5 * (profile_M[index] + profile_M[index + 1]), 0.0)
        step = (t1 - t0) / 4.0
        for _ in range(4):
            dR = ksyn - kdeg * R - kon * c * R + koff * RC - kint * RC
            dRC = kon * c * R - koff * RC - kint * RC
            R = max(0.0, R + dR * step)
            RC = max(0.0, RC + dRC * step)
        out.append(RC / max(R + RC, 1e-12))
    return out


def lnp_profile(prime_day, boost_day, anti_peg=0.5, horizon=150.0, dt=0.25, parameters=None):
    """Normalized LNP depot/lymph-node/plasma/liver/spleen antigen profile."""
    params = {
        "depot_to_lymph": 0.8, "depot_to_plasma": 0.2, "lymph_clear": 0.3,
        "plasma_clear": 2.0, "liver": 1.0, "spleen": 0.5,
        "translate": 0.7, "antigen_degradation": 0.15,
    }
    if parameters:
        params.update({key: float(value) for key, value in parameters.items()})
    depot = lymph = plasma = liver = spleen = antigen = 0.0
    times = []
    values = []
    steps = int(round(horizon / dt))
    for step in range(steps + 1):
        day = step * dt
        if abs(day - prime_day) < 1e-9:
            depot += 1.0
        if abs(day - boost_day) < 1e-9:
            depot += 1.0 / (1.0 + anti_peg)
        times.append(day)
        values.append(antigen)
        d_depot = -(params["depot_to_lymph"] + params["depot_to_plasma"]) * depot
        d_lymph = params["depot_to_lymph"] * depot - params["lymph_clear"] * lymph
        d_plasma = params["depot_to_plasma"] * depot - params["plasma_clear"] * plasma
        d_liver = params["liver"] * plasma
        d_spleen = params["spleen"] * plasma
        d_antigen = params["translate"] * lymph - params["antigen_degradation"] * antigen
        depot += d_depot * dt
        lymph += d_lymph * dt
        plasma += d_plasma * dt
        liver += d_liver * dt
        spleen += d_spleen * dt
        antigen += d_antigen * dt
    peak = max(values) if max(values) > 0 else 1.0
    return {"times_days": times, "antigen": values,
            "normalized_by_day": {int(round(day)): value / peak for day, value in zip(times, values)},
            "peak_antigen": peak, "antigen_auc": float(sum(values) * dt),
            "anti_peg": anti_peg, "parameters": params,
            "prime_day": prime_day, "boost_day": boost_day,
            "note": "declared reduced-order LNP/mRNA model; not measured biodistribution"}
