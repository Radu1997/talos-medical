"""Cohort-level PK feasibility for ERBB2 hybrid scenarios."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np

from onkorag.integrations.exposure import simulate_two_compartment
from onkorag.integrations.pk_pd import (
    calibrated_profile, free_tumor_profile, load_pk, load_tdm, occupancy,
    safe_dose_for_occupancy, tmdd_occupancy,
)

ROOT = Path(__file__).resolve().parents[3]
SCENARIOS = ROOT / "experiments/hybrid-vaccine-scenarios/scenarios.jsonl"
OUT = ROOT / "experiments/pk-cohort"
TIMES = [index * 6.0 for index in range(0, 14 * 4 + 1)]


def run():
    scenarios = [json.loads(line) for line in SCENARIOS.read_text().splitlines() if line]
    erbb2 = [row for row in scenarios if row["tumor"]["target_gene"] == "ERBB2"]
    reference = load_pk("lapatinib")
    reference_cmax = load_tdm("lapatinib")["cmax_mg_L"]
    calibration = calibrated_profile(reference, reference_cmax)["calibration_factor"]
    rows = []
    for scenario in erbb2:
        drug = scenario["drug"]
        ic50 = float(drug["analog_ic50_mutant_nM"]) * 1e-9
        target = float(drug["safe_target_occupancy"])
        safe = safe_dose_for_occupancy(reference, ic50, target, reference_cmax)
        local = dict(reference)
        local["dose_mg"] = safe["safe_dose_mg"]
        local["doses"] = 14
        plasma = [value * calibration for value in simulate_two_compartment(local, TIMES)]
        free = free_tumor_profile(plasma, reference)
        simple = [occupancy(value, ic50) for value in free]
        tmdd = tmdd_occupancy(free, TIMES, ic50)
        rows.append({
            "scenario_id": scenario["scenario_id"],
            "scenario_class": scenario["scenario_class"],
            "vaccine_feasible": scenario["vaccine_feasible"],
            "safe_dose_mg": safe["safe_dose_mg"],
            "peak_simple_occupancy": max(simple),
            "peak_tmdd_occupancy": max(tmdd) if tmdd else 0.0,
            "simple_above_0.3": max(simple) >= 0.3,
            "tmdd_above_0.3": (max(tmdd) >= 0.3) if tmdd else False,
        })
    by_class = {}
    for cls in sorted({row["scenario_class"] for row in rows}):
        subset = [row for row in rows if row["scenario_class"] == cls]
        by_class[cls] = {
            "n": len(subset),
            "simple_above_0.3": sum(row["simple_above_0.3"] for row in subset),
            "tmdd_above_0.3": sum(row["tmdd_above_0.3"] for row in subset),
            "median_safe_dose_mg": float(np.median([row["safe_dose_mg"] for row in subset]))
            if subset else None,
        }
    summary = {
        "clinical_release": False,
        "status": "cohort_pk_feasibility",
        "n_erbb2_scenarios": len(rows),
        "n_unsupported_target_scenarios": len(scenarios) - len(rows),
        "supported_target": "ERBB2",
        "safe_dose_mg_median": float(np.median([row["safe_dose_mg"] for row in rows])),
        "simple_above_0.3": sum(row["simple_above_0.3"] for row in rows),
        "tmdd_above_0.3": sum(row["tmdd_above_0.3"] for row in rows),
        "by_class": by_class,
        "note": "Analogue PK is a lapatinib parent proxy; TMDD parameters are assumptions.",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
