"""Publish the optional patient-conditioned forecast candidate and its arm status."""
from __future__ import annotations

import json
import math
from pathlib import Path

from onkorag.workflows import clinical_forecast as cf
from onkorag.workflows.bridge_store import read_json
from onkorag.research.atomic_io import write_json

SCHEMA = "cellgamma-trajectory-candidate.v1"


def _clinical_case(patient, cohort):
    subject = next(s for s in cohort["subjects"] if s["patient"] == patient["patient_id"])
    return {"patient": patient["patient_id"], "baseline": float(subject["visits"][0][1]),
            "visits": sorted(subject["visits"]), **patient["clinical"]}


def publish(eligibility_path, comparator_path, cohort_path, trajectory_key, out, rna_path=None):
    eligibility = read_json(Path(eligibility_path))
    comparator = read_json(Path(comparator_path))
    cohort = read_json(Path(cohort_path))
    if eligibility.get("clinical_release") is not False or comparator.get("clinical_release") is not False:
        raise ValueError("Expected research-only eligibility and comparator artifacts")
    if eligibility["coverage"]["cohort"] != len(cohort["subjects"]):
        raise ValueError("Eligibility manifest and measured cohort disagree")
    if not comparator.get("model_parameters"):
        raise ValueError("Clinical comparator has no frozen parameters")
    parameters = comparator["model_parameters"]
    adjustment = {"means": parameters["means"], "weights": parameters["weights"]}
    patients = []
    abstained = 0
    for patient in eligibility["patients"]:
        case = _clinical_case(patient, cohort)
        if not patient["baseline_supported"]:
            abstained += 1
            patients.append({"patient_id": patient["patient_id"], "split": patient["split"],
                             "status": "abstained", "reason": "baseline_outside_frozen_support",
                             "baseline_ftv_cc": case["baseline"], "points": []})
            continue
        kinetic_model = comparator.get("kinetic_model")
        if not kinetic_model:
            raise ValueError("Clinical comparator has no frozen kinetic model")
        points = [{"day": float(t), "predicted_ftv_cc": cf.predict(case, t, kinetic_model, adjustment)}
                  for t, _ in case["visits"] if t <= kinetic_model["maximum_observed_time"]]
        patients.append({"patient_id": patient["patient_id"], "split": patient["split"],
                         "status": "evaluated", "baseline_ftv_cc": case["baseline"],
                         "points": points})
    payload = {"schema_version": 1, "clinical_release": False,
               "scope": "baseline-clinical FTV candidate; RNA arms exploratory when evaluated",
               "trajectory_stage": trajectory_key,
               "eligibility_sha256": eligibility.get("cohort_sha256"),
               "arms": [
                   {"arm": "persistence", "status": "evaluated"},
                   {"arm": "frozen_kinetic", "status": "evaluated"},
                   {"arm": "clinical", "status": "evaluated",
                    "metrics": comparator["metrics"], "paired": comparator["paired"],
                    "windows": comparator["windows"], "calibration": comparator["calibration"]},
                   {"arm": "clinical_expression_control", "status": "awaiting_evidence",
                    "reason": "GSE22226 expression values and platform mapping are not packaged; no frozen single-sample summary"},
                   {"arm": "clinical_cellgamma", "status": "awaiting_evidence",
                    "reason": "leakage-audited source checkpoint and single-sample CellGamma adapter are not built"},
               ],
               "coverage": {"patients": len(patients), "evaluated": len(patients) - abstained,
                            "abstained": abstained,
                            "rna_eligible": eligibility["coverage"]["held_out_evaluable"]},
               "patients": patients}
    rna = read_json(Path(rna_path)) if rna_path and Path(rna_path).is_file() else None
    if rna:
        for arm in payload["arms"]:
            if arm["arm"] in ("clinical_expression_control", "clinical_cellgamma"):
                arm.pop("reason", None)
                arm.update({"status": "evaluated_exploratory", "metrics": rna["metrics"],
                            "paired": rna["paired"], "coverage": rna["coverage"]})
                arm["own_mae"] = rna["metrics"][
                    "clinical_expression" if arm["arm"] == "clinical_expression_control"
                    else "clinical_cellgamma"]
        payload["rna_benchmark"] = {"coverage": rna["coverage"], "metrics": rna["metrics"],
                                    "paired": rna["paired"]}
    write_json(Path(out) / "candidate-forecasts.json", payload)
    return {"status": "evaluated_clinical_and_rna" if rna else "evaluated_clinical_awaiting_rna",
            "clinical_release": False, "patients": len(patients), "evaluated": len(patients) - abstained,
            "abstained": abstained,
            "rna_evaluable_held_out": eligibility["coverage"]["held_out_evaluable"],
            "rna_scored": int(rna["coverage"]["scored"]) if rna else 0}
