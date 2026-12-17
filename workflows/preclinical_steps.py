"""Computational versions of the four preclinical next-step experiments."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.stats import qmc, spearmanr

from onkorag.integrations.exposure import simulate_two_compartment
from onkorag.integrations.pk_pd import (
    calibrated_profile,
    free_tumor_profile,
    lnp_profile,
    load_cell,
    load_pk,
    load_tdm,
    occupancy,
    safe_dose_for_occupancy,
    tmdd_occupancy,
)

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/preclinical-steps"
HOURS = [index * 6.0 for index in range(0, 150 * 4 + 1)]


def _analog_profile():
    reference = load_pk("lapatinib")
    reference_cmax = load_tdm("lapatinib")["cmax_mg_L"]
    calibration = calibrated_profile(reference, reference_cmax)["calibration_factor"]
    analog_ic50 = load_cell("lapatinib-343944a27f28e035")["ic50_uM"] * 1e-6
    safe = safe_dose_for_occupancy(reference, analog_ic50, 0.411764705882353, reference_cmax)
    local = dict(reference)
    local["dose_mg"] = safe["safe_dose_mg"]
    local["doses"] = 14
    plasma = [value * calibration for value in simulate_two_compartment(local, HOURS)]
    free = free_tumor_profile(plasma, reference)
    return reference, reference_cmax, analog_ic50, safe, free


def _spearman(samples, values, names):
    rows = []
    for index, name in enumerate(names):
        result = spearmanr(samples[:, index], values)
        rows.append({"parameter": name,
                     "spearman_r": float(result.statistic) if np.isfinite(result.statistic) else 0.0,
                     "p_value": float(result.pvalue) if np.isfinite(result.pvalue) else 1.0})
    rows.sort(key=lambda row: abs(row["spearman_r"]), reverse=True)
    return rows


def step1_tmdd():
    reference, reference_cmax, analog_ic50, safe, free = _analog_profile()
    names = ["kon", "kdeg", "kint", "kd_factor"]
    ranges = np.array([[1e5, 1e7], [0.005, 0.2], [0.01, 0.5], [0.5, 5.0]])
    samples = qmc.scale(qmc.LatinHypercube(d=len(names), seed=20261217).random(n=256),
                        ranges[:, 0], ranges[:, 1])
    values = []
    simple_peak = max(occupancy(value, analog_ic50) for value in free)
    for kon, kdeg, kint, kd_factor in samples:
        profile = tmdd_occupancy(free, HOURS, analog_ic50 * kd_factor,
                                 kon=kon, kint=kint, kdeg=kdeg)
        values.append(max(profile) if profile else 0.0)
    values = np.array(values)
    summary = {
        "clinical_release": False,
        "status": "computational_tmdd_sensitivity",
        "measured": False,
        "simple_peak_occupancy": simple_peak,
        "tmdd_peak_occupancy": {
            "p5": float(np.percentile(values, 5)),
            "median": float(np.percentile(values, 50)),
            "p95": float(np.percentile(values, 95)),
        },
        "fraction_above_0.3": float(np.mean(values >= 0.3)),
        "fraction_above_0.4": float(np.mean(values >= 0.4)),
        "ranges": {"kon": [1e5, 1e7], "kdeg": [0.005, 0.2], "kint": [0.01, 0.5], "kd_factor": [0.5, 5.0]},
        "sensitivity": _spearman(samples, values, names),
        "decision": "measure TMDD; do not assume simple occupancy",
    }
    return summary


def step2_target_engagement():
    reference, reference_cmax, analog_ic50, safe, free = _analog_profile()
    simple = [occupancy(value, analog_ic50) for value in free]
    pathway = [value / (value + 0.5) for value in simple]
    standard = calibrated_profile(reference, reference_cmax)
    free_standard = free_tumor_profile(standard["calibrated_mg_L"], reference)
    lapatinib_ic50 = load_cell("lapatinib")["ic50_uM"] * 1e-6
    standard_occupancy = [occupancy(value, lapatinib_ic50) for value in free_standard]
    return {
        "clinical_release": False,
        "status": "computational_target_engagement",
        "measured": False,
        "safe_dose_mg": safe["safe_dose_mg"],
        "analog_peak_occupancy": max(simple),
        "analog_pathway_suppression_peak": max(pathway),
        "lapatinib_peak_occupancy": max(standard_occupancy),
        "assumption": "pathway_suppression uses EC50=0.5 in occupancy units; no CETSA/NanoBRET data",
        "decision": "run CETSA/NanoBRET and pERBB2/pERK assay",
    }


def step3_icd():
    reference, reference_cmax, analog_ic50, safe, free = _analog_profile()
    occupancy_profile = [occupancy(value, analog_ic50) for value in free]
    icd_max = 0.76
    ec50 = 0.30
    icd_profile = [icd_max * value / (value + ec50) for value in occupancy_profile]
    required = 0.5
    # solve icd_max * o/(o+ec50) = required
    required_occupancy = required * ec50 / max(1e-9, icd_max - required)
    return {
        "clinical_release": False,
        "status": "computational_exposure_linked_icd",
        "measured": False,
        "safe_dose_mg": safe["safe_dose_mg"],
        "peak_occupancy": max(occupancy_profile),
        "peak_icd_score": max(icd_profile),
        "mean_icd_score": float(np.mean(icd_profile)),
        "icd_threshold": required,
        "required_occupancy_for_threshold": required_occupancy,
        "assumption": "ICD = 0.76 * occupancy/(occupancy+0.30); no calreticulin/ATP/HMGB1 assay",
        "decision": "safe dose fails an assumed ICD threshold of 0.5; measure ICD",
    }


def step4_lnp():
    names = ["depot_to_lymph", "depot_to_plasma", "lymph_clear", "translate",
             "antigen_degradation", "anti_peg"]
    ranges = np.array([[0.2, 1.2], [0.05, 0.5], [0.1, 1.0], [0.3, 1.2], [0.05, 0.5], [0.0, 1.0]])
    samples = qmc.scale(qmc.LatinHypercube(d=len(names), seed=20261217).random(n=256),
                        ranges[:, 0], ranges[:, 1])
    peaks, aucs = [], []
    for sample in samples:
        values = dict(zip(names, sample.tolist()))
        anti_peg = values.pop("anti_peg")
        profile = lnp_profile(42.0, 56.0, anti_peg=anti_peg, parameters=values, dt=0.5)
        peaks.append(profile["peak_antigen"])
        aucs.append(profile["antigen_auc"])
    peaks, aucs = np.array(peaks), np.array(aucs)
    return {
        "clinical_release": False,
        "status": "computational_lnp_sensitivity",
        "measured": False,
        "calibration_status": "blocked_no_measured_lnp_biodistribution",
        "peak_antigen": {"p5": float(np.percentile(peaks, 5)),
                         "median": float(np.percentile(peaks, 50)),
                         "p95": float(np.percentile(peaks, 95))},
        "antigen_auc": {"p5": float(np.percentile(aucs, 5)),
                        "median": float(np.percentile(aucs, 50)),
                        "p95": float(np.percentile(aucs, 95))},
        "sensitivity": _spearman(samples, peaks, names),
        "decision": "measure LNP biodistribution, translation and anti-PEG before calibration",
    }


def run():
    payload = {
        "clinical_release": False,
        "status": "preclinical_computational_steps",
        "steps": {
            "1_tmdd": step1_tmdd(),
            "2_target_engagement": step2_target_engagement(),
            "3_exposure_linked_icd": step3_icd(),
            "4_lnp_mrna": step4_lnp(),
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return payload


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
