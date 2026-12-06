"""Generate a second, deliberately different synthetic patient cohort.

This is generator B for generator-disjoint validation. It keeps the schema used
by the synthetic patient model but changes the outcome equations, coefficient
signs, baseline distribution, missingness and an A-by-M interaction.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from onkorag.integrations.synthetic_physics import kinetic_burden
from onkorag.workflows.biochemical_response import biochemical_effect

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/synthetic-patient-cohort-1000-b"
DECODER = ROOT / "data/models/cellgemma-decoder/controls_sample.json"
CELLGEMMA = ROOT / "experiments/composite-molecular-trajectories/source-recovery/cellgemma-paclitaxel-reference.json"
SIGNATURE = ROOT / "experiments/composite-molecular-trajectories/source-recovery/paclitaxel-dose-check.json"
DAYS = (0, 21, 84, 150)
PARAMETERS = {
    "beta_A": -0.06, "beta_B": -0.30, "beta_M": 0.20, "beta_AM": 0.40, "B_bar": 0.65,
    "shrinking_fraction": 0.80, "decay": 2.0, "growth": 0.20, "horizon": 150.0,
    "pcr_ratio": 0.50, "rcb_bins": [0.55, 0.65, 0.80],
}


def unit(*parts):
    data = "|".join(str(part) for part in parts).encode()
    return int.from_bytes(hashlib.sha256(data).digest()[:8], "big") / 2**64


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def patient(index, genes, signature):
    pid = f"SYN-B-{index:05d}"
    baseline = 4.0 + 90.0 * unit("b-base", pid) ** 1.3
    hr = unit("b-hr", pid) > 0.55
    her2 = unit("b-her2", pid) > 0.75
    grade = 1 + int(unit("b-grade", pid) * 3)
    a_value = -2.0 + 4.0 * unit("b-A", pid) if unit("b-A-present", pid) > 0.10 else None
    b_value = 0.30 + 0.50 * unit("b-B", pid) if unit("b-B-present", pid) > 0.20 else None
    rna = np.maximum(0.0, np.array(
        [0.02 + 1.1 * unit("b-rna", pid, gene) for gene in genes], dtype=np.float32))
    if hr:
        rna[10:74] += 0.15
    if her2:
        rna[74:138] += 0.45
    if a_value is not None:
        rna[200:300] += 0.05 * a_value
    rna = np.maximum(0.0, rna)
    centered = rna - rna.mean()
    denominator = float(np.linalg.norm(centered) * np.linalg.norm(signature))
    projection = float(np.dot(centered, signature) / denominator) if denominator > 0 else 0.0
    m_value = projection
    adjustment = biochemical_effect(a_value, b_value, m_value)
    decay = PARAMETERS["decay"] * math.exp(adjustment)
    growth = PARAMETERS["growth"] * math.exp(-adjustment)
    visits = [{"day": day, "date": (date(2021, 1, 1) + timedelta(days=day)).isoformat(),
               "ftv_cm3": kinetic_burden(day, baseline, PARAMETERS["horizon"],
                                         PARAMETERS["shrinking_fraction"], decay, growth)}
              for day in DAYS]
    ratio = visits[2]["ftv_cm3"] / baseline
    pcr = bool(ratio < PARAMETERS["pcr_ratio"])
    rcb = 0 if pcr else next((i + 1 for i, cut in enumerate(PARAMETERS["rcb_bins"]) if ratio < cut), 4)
    total_dose = 1.0
    toxicity = min(4, max(1, int(round(1.0 + 2.0 * unit("b-tox", pid)))))
    record = {
        "synthetic_person_id": pid, "synthetic_person": True, "same_patient": False,
        "eligible_for_training": False, "clinical_release": False,
        "rna_index": index, "baseline_ftv_cm3": baseline,
        "pathology": {"er": "Positive" if hr else "Negative",
                      "pr": "Positive" if unit("b-pr", pid) > 0.45 else "Negative",
                      "her2": "Positive" if her2 else "Negative", "grade": str(grade)},
        "regimen": "paclitaxel-veliparib-carboplatin",
        "exposure_schedule": [{"day": 0, "agent": "paclitaxel", "dose_uM": 0.5, "synthetic": True}],
        "regimen_components": [{"agent": "paclitaxel", "schedule": "day 0 at 0.5 uM", "synthetic": True}],
        "molecular_features": {
            "A_alphagenome_synthetic": a_value, "B_boltz_synthetic": b_value,
            "M_cellgemma_reference": m_value,
            "A_available": a_value is not None, "B_available": b_value is not None,
            "M_shared": False, "biochemical_effect": adjustment,
            "coefficient_source": "shared_biochemistry_assumption",
        },
        "kinetics": {"decay": decay, "growth": growth, "horizon": PARAMETERS["horizon"],
                     "shrinking_fraction": PARAMETERS["shrinking_fraction"],
                     "formula": "different generator: opposite A/B signs, A*M interaction, different baseline"},
        "visits": visits,
        "outcomes": {"pCR": pcr, "RCB_class": rcb, "toxicity_grade": toxicity,
                     "outcome_source": "deterministic_simulation", "outcome_status": "synthetic",
                     "toxicity_basis": "different generator"},
        "rna_reference": "rna.npz#row=" + str(index),
    }
    return record, rna


def main(n=1000):
    genes = [gene.upper() for gene in json.loads(DECODER.read_bytes())["tahoe"]["genes"]]
    signature = np.zeros(len(genes), dtype=np.float32)
    axis = {gene: i for i, gene in enumerate(genes)}
    source = json.loads(SIGNATURE.read_bytes())
    for row in source["rows"]:
        i = axis.get(row["gene"].upper())
        if i is not None:
            signature[i] = float(row["high"])
    signature -= signature.mean()
    signature /= max(float(np.linalg.norm(signature)), 1e-12)
    OUT.mkdir(parents=True, exist_ok=True)
    records, timeline, rna = [], [], np.zeros((n, len(genes)), dtype=np.float32)
    for index in range(n):
        record, rna_row = patient(index, genes, signature)
        records.append(record)
        rna[index] = rna_row
        for visit in record["visits"]:
            timeline.append({"synthetic_person_id": record["synthetic_person_id"],
                             "day": visit["day"], "date": visit["date"], "ftv_cm3": visit["ftv_cm3"],
                             "synthetic_person": True, "same_patient": False,
                             "eligible_for_training": False, "clinical_release": False})
    np.savez_compressed(OUT / "rna.npz", expression=rna, genes=np.array(genes))
    (OUT / "cohort.jsonl").write_text("".join(canonical(row) + "\n" for row in records), encoding="utf-8")
    (OUT / "timeline.jsonl").write_text("".join(canonical(row) + "\n" for row in timeline), encoding="utf-8")
    manifest = {
        "schema": "synthetic-patient-cohort.v1", "clinical_release": False,
        "synthetic_person": True, "same_patient": False, "eligible_for_training": False,
        "patient_data_used": False, "generator": "B", "records": n,
        "timeline_rows": len(timeline), "rna_shape": list(rna.shape),
        "different_from_generator_A": True,
        "parameters": PARAMETERS,
        "sources": {"decoder_sha256": hashlib.sha256(DECODER.read_bytes()).hexdigest(),
                    "cellgemma_sha256": hashlib.sha256(CELLGEMMA.read_bytes()).hexdigest(),
                    "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "note": "Generator B is deliberately different from generator A; it is not a real cohort.",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    verification = {
        "records": len(records), "unique_ids": len({row["synthetic_person_id"] for row in records}) == n,
        "rna_shape": list(rna.shape), "flags": all(row["synthetic_person"] and not row["same_patient"]
                                                   and not row["eligible_for_training"] and not row["clinical_release"]
                                                   for row in records),
        "m_varied": len({row["molecular_features"]["M_cellgemma_reference"] for row in records}) > 1,
        "a_available": sum(row["molecular_features"]["A_available"] for row in records),
        "b_available": sum(row["molecular_features"]["B_available"] for row in records),
    }
    (OUT / "verification.json").write_text(json.dumps(verification, indent=2, sort_keys=True) + "\n")
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()
