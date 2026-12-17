"""Simulated wet-lab assay suite for VAX-00000.

This is a computational wet-lab simulation, not an executed experiment. It uses
the current PK/PD, target-engagement, ICD, LNP and vaccine-design estimates.
"""
from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

from onkorag.integrations.pk_pd import load_cell, load_pk

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "experiments/vaccine-design/VAX-00000.json"
PK_EXPERIMENT = ROOT / "experiments/hybrid-pk-experiment/summary.json"
PRECLINICAL = ROOT / "experiments/preclinical-steps/summary.json"
OUT = ROOT / "experiments/virtual-wet-lab/VAX-00000"


def hill_viability(concentration_uM, ic50_uM, emax=0.85, hill=1.5):
    value = (concentration_uM / max(ic50_uM, 1e-12)) ** hill
    return 100.0 * (1.0 - emax * value / (value + 1.0))


def _noise(value, rng, cv=0.08):
    return max(0.0, value * math.exp(rng.gauss(0.0, cv)))


def dose_response(drug, ic50_uM, concentrations, rng, replicates=3):
    rows = []
    for concentration in concentrations:
        for replicate in range(1, replicates + 1):
            predicted = hill_viability(concentration, ic50_uM)
            rows.append({
                "drug": drug,
                "concentration_uM": concentration,
                "replicate": replicate,
                "simulated_viability_percent": round(_noise(predicted, rng), 2),
            })
    return rows


def run():
    design = json.loads(DESIGN.read_text()) if DESIGN.is_file() else {}
    pk_experiment = json.loads(PK_EXPERIMENT.read_text()) if PK_EXPERIMENT.is_file() else {}
    preclinical = json.loads(PRECLINICAL.read_text()) if PRECLINICAL.is_file() else {}
    rng = random.Random(20261217)
    lapatinib_ic50 = load_cell("lapatinib")["ic50_uM"]
    analog_ic50 = load_cell("lapatinib-343944a27f28e035")["ic50_uM"]
    lapatinib_concentrations = [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0]
    analog_concentrations = [0.0001, 0.0003, 0.001, 0.003, 0.01, 0.03, 0.1, 0.3]
    rows = dose_response("lapatinib", lapatinib_ic50, lapatinib_concentrations, rng) + \
           dose_response("analog", analog_ic50, analog_concentrations, rng)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "dose_response.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    plate = [{"well": chr(65 + index // 3) + str(index % 3 + 1), **row}
             for index, row in enumerate(rows)]
    with (OUT / "plate_map.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(plate[0]))
        writer.writeheader()
        writer.writerows(plate)
    target = preclinical.get("steps", {}).get("2_target_engagement", {})
    icd = preclinical.get("steps", {}).get("3_exposure_linked_icd", {})
    lnp = preclinical.get("steps", {}).get("4_lnp_mrna", {})
    tmdd = preclinical.get("steps", {}).get("1_tmdd", {})
    vaccine = design.get("vaccine", {})
    neoantigens = vaccine.get("neoantigens", [])
    binding_quality = (
        sum(max(0.0, 1.0 - row["ic50_nM"] / 500.0) for row in neoantigens) / len(neoantigens)
        if neoantigens else 0.0
    )
    tcell = {
        "relative_activation": binding_quality,
        "simulated_elispot_spots_per_1e5": round(100.0 * binding_quality, 2),
        "simulated_ifng_pg_ml": round(500.0 * binding_quality, 2),
        "measured": False,
        "note": "relative model values; no ELISpot or IFN-gamma assay was run",
    }
    payload = {
        "clinical_release": False,
        "status": "simulated_wet_lab",
        "wet_lab_executed": False,
        "measured": False,
        "cell_line": "SK-BR-3 (ERBB2-positive, modelled)",
        "protocol": {
            "dose_range": "8-point, 3 replicates",
            "readouts": ["viability", "target occupancy", "pathway suppression",
                         "ICD markers", "T-cell activation", "LNP antigen expression"],
        },
        "dose_response_rows": len(rows),
        "lapatinib_ic50_uM": lapatinib_ic50,
        "analog_ic50_uM": analog_ic50,
        "target_engagement": target,
        "tmdd": tmdd,
        "icd": icd,
        "lnp": lnp,
        "t_cell": tcell,
        "toxicity": design.get("toxicity", {}),
        "hybrid_simulation": pk_experiment.get("simulation", {}),
        "decision": {
            "safe_dose_target_occupancy": target.get("analog_peak_occupancy"),
            "tmdd_peak_occupancy": tmdd.get("tmdd_peak_occupancy", {}).get("median"),
            "icd_peak": icd.get("peak_icd_score"),
            "icd_threshold": icd.get("icd_threshold"),
            "lnp_calibration": lnp.get("calibration_status"),
        },
        "notes": [
            "This is a simulated wet-lab, not an executed assay.",
            "Values are derived from the current PK/PD, neoantigen and LNP models.",
            "Measured viability, target engagement, ICD and T-cell data are unavailable.",
        ],
    }
    (OUT / "summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return payload


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
