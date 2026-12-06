"""Join verified MRI mask volumes with measured core-lab FTV visits into patient timelines."""
from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path

from onkorag.core.artifacts import file_sha256
from onkorag.research.atomic_io import write_json
from onkorag.workflows import tumor_trajectories
from onkorag.workflows.bridge_store import read_json

SCHEMA = "trajectory-imaging-timeline.v1"
FTV_STUDY = "I-SPY1 UCSF FTVpe 70%"
ENDPOINTS = ("predicted_anatomical_volume", "core_lab_serial_ftv",
             "expert_baseline_stv", "package_baseline_ftv")


def _date(text):
    return datetime.strptime(str(text), "%Y%m%d")


def _cc(value, unit):
    value = float(value)
    if unit == "mm3":
        return value / 1000.0
    if unit == "cm3":
        return value
    raise ValueError(f"Unsupported volume unit {unit!r}")


def verify_inventory(root, manifest):
    root = Path(root)
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("Missing pinned source inventory")
    for name, record in files.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError(f"Missing source file {name}")
        if file_sha256(path) != record["sha256"]:
            raise ValueError(f"Source checksum mismatch: {name}")


def _source_hash(source, name):
    record = source["files"].get(name)
    return record["sha256"] if record else None


def build_timeline(predicted, inputs, cohort, comparison, source, source_root,
                   trajectory_result, trajectory_key):
    verify_inventory(source_root, source)
    predicted_rows = predicted.get("series", [])
    if not predicted_rows:
        raise ValueError("Imaging stage published no predicted volumes")
    cases = {case["case"]: case for case in inputs}
    if len(cases) != len(inputs):
        raise ValueError("Duplicate imaging input case")
    imaging = {}
    for row in predicted_rows:
        key = (row["patient"], row["study_uid"])
        if key in imaging:
            raise ValueError(f"{row['patient']} {row['study_uid']}: duplicate imaging visit")
        if row["case"] not in cases:
            raise ValueError(f"{row['patient']}: missing imaging input for {row['case']}")
        imaging[key] = row

    subjects = {s["patient"]: s for s in cohort["subjects"]}
    measured = {}
    origin = {}
    for patient, subject in subjects.items():
        measurements = subject.get("measurements", [])
        if not measurements:
            continue
        dates = [_date(m["date"]) for m in measurements]
        origin[patient] = min(dates)
        first = min(measurements, key=lambda m: _date(m["date"]))
        if first.get("visit_description") != "baseline":
            raise ValueError(f"{patient}: earliest available scan is not a documented baseline")
        for measurement in measurements:
            key = (patient, measurement["study_uid"])
            if key in measured:
                raise ValueError(f"{patient} {measurement['study_uid']}: duplicate measured visit")
            measured[key] = measurement

    scored = {p: r for p, r in comparison.get("patients", {}).items() if r.get("status") == "scored"}
    patients = sorted({p for p, _ in imaging})
    timelines = []
    coverage = {"patients": len(patients), "visits": 0, "predicted_volumes": 0,
                "core_lab_serial_ftv": 0, "expert_baseline_stv": 0, "package_baseline_ftv": 0,
                "baseline_reference_visits": 0, "missing_expert_reference": []}
    for patient in patients:
        subject = subjects.get(patient)
        if subject is None:
            raise ValueError(f"{patient}: predicted patient absent from measured cohort")
        rows = [row for (p, _), row in imaging.items() if p == patient]
        rows.sort(key=lambda row: row["day_from_first_scan"])
        if patient not in origin:
            raise ValueError(f"{patient}: measured cohort has no baseline date")
        baseline_day = (origin[patient] - origin[patient]).days
        baseline_measurements = [m for (p, _), m in measured.items() if p == patient and
                                 m.get("visit_description") == "baseline"]
        if len(baseline_measurements) != 1:
            raise ValueError(f"{patient}: expected one documented baseline visit")
        baseline_uid = baseline_measurements[0]["study_uid"]
        reference = scored.get(patient)
        if reference is not None and reference.get("study_uid") != baseline_uid:
            raise ValueError(f"{patient}: baseline reference study UID differs from measured baseline")
        baseline_prediction = imaging.get((patient, baseline_uid))
        if baseline_prediction is None:
            raise ValueError(f"{patient}: no predicted baseline volume for the documented baseline")
        if reference is not None:
            case = cases[baseline_prediction["case"]]
            if reference.get("source_series_uid") != case["series_uid"]:
                raise ValueError(f"{patient} baseline: source MRI series UID mismatch")
            if reference.get("prediction_sha256") != baseline_prediction["mask_sha256"]:
                raise ValueError(f"{patient} baseline: prediction SHA-256 mismatch")
            if not math.isclose(float(reference["native_prediction_cc"]),
                                float(baseline_prediction["volume_mm3"]) / 1000.0, rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError(f"{patient} baseline: prediction volume differs from spatial comparison")
            for kind, name in (("stv", "masks_stv_manual"), ("ftv", "masks_ftv")):
                block = reference.get(kind)
                if not block:
                    continue
                filename = f"NIfTI-Files/{name}/{patient}.nii.gz"
                expected = _source_hash(source, filename)
                if expected is None:
                    raise ValueError(f"{patient} baseline: missing pinned {kind} reference")
                if file_sha256(Path(source_root) / filename) != expected:
                    raise ValueError(f"{patient} baseline: {kind} reference checksum mismatch")

        visits = []
        for row in rows:
            key = (patient, row["study_uid"])
            measurement = measured.get(key)
            if measurement is None:
                raise ValueError(f"{patient} {row['study_uid']}: no measured core-lab visit")
            elapsed = (_date(measurement["date"]) - origin[patient]).days
            if elapsed != row["day_from_first_scan"]:
                raise ValueError(f"{patient} {measurement['visit']}: conflicting clock "
                                 f"({elapsed} measured vs {row['day_from_first_scan']} predicted)")
            case = cases[row["case"]]
            if case["study_uid"] != row["study_uid"]:
                raise ValueError(f"{patient} {measurement.get('visit')}: input study UID differs from predicted visit")
            endpoints = {
                "predicted_anatomical_volume": {
                    "endpoint_id": "predicted_anatomical_volume", "evidence_class": "predicted",
                    "value": float(row["volume_mm3"]) / 1000.0, "unit": "cm3",
                    "native_value": float(row["volume_mm3"]), "native_unit": "mm3",
                    "source_ref": f"mask:{row.get('mask_sha256', '')}",
                    "mask_sha256": row.get("mask_sha256"), "case": row["case"],
                },
                "core_lab_serial_ftv": {
                    "endpoint_id": "core_lab_serial_ftv", "evidence_class": "measured",
                    "value": _cc(measurement["cc"], "cm3"), "unit": "cm3",
                    "native_value": float(measurement["cc"]), "native_unit": "cm3",
                    "source_ref": measurement.get("source_ref"),
                    "reference_seg_series_uid": measurement.get("series_uid"),
                    "dicom_sha256": measurement.get("dicom_sha256"),
                    "voxel_count": measurement.get("voxel_count"),
                    "label": measurement.get("label"), "ser_max": measurement.get("ser_max"),
                },
            }
            missing = []
            comparison_block = None
            if elapsed == baseline_day and reference is not None:
                comparison_block = {"stv": None, "ftv": None}
                for kind, endpoint in (("stv", "expert_baseline_stv"), ("ftv", "package_baseline_ftv")):
                    block = reference.get(kind)
                    if not block:
                        continue
                    name = "masks_stv_manual" if kind == "stv" else "masks_ftv"
                    filename = f"NIfTI-Files/{name}/{patient}.nii.gz"
                    endpoints[endpoint] = {
                        "endpoint_id": endpoint, "evidence_class": "measured",
                        "value": float(block["reference_volume_cc"]), "unit": "cm3",
                        "source_ref": f"NIfTI-Files/{name}/{patient}.nii.gz",
                        "reference_mask_sha256": _source_hash(source, filename),
                    }
                    comparison_block[kind] = {
                        "dice": float(block["dice"]), "dice_unit": "dimensionless",
                        "reference_volume_cc": float(block["reference_volume_cc"]),
                        "reference_mask_sha256": _source_hash(source, filename),
                        "prediction_sha256": reference.get("prediction_sha256"),
                        "scoring_grid": "reference_grid",
                    }
                    coverage[endpoint] += 1
            else:
                if elapsed != baseline_day:
                    for endpoint in ("expert_baseline_stv", "package_baseline_ftv"):
                        missing.append({"endpoint_id": endpoint, "reason": "not_released_for_followup"})
            if reference is None and elapsed == baseline_day:
                missing.extend([
                    {"endpoint_id": "expert_baseline_stv", "reason": "absent_from_manual_mask_inventory"},
                    {"endpoint_id": "package_baseline_ftv", "reason": "absent_from_manual_mask_inventory"},
                ])
            review = []
            if endpoints["predicted_anatomical_volume"]["value"] > 0 and endpoints["core_lab_serial_ftv"]["value"] == 0:
                review.append("predicted_volume_with_zero_measured_ftv")
            visits.append({
                "patient_id": patient, "study_uid": row["study_uid"],
                "visit_label": measurement.get("visit"), "visit_description": measurement.get("visit_description"),
                "elapsed_days": elapsed, "source_mri_series_uid": case["series_uid"],
                "reference_seg_series_uid": measurement.get("series_uid"),
                "endpoints": endpoints, "spatial_comparison": comparison_block,
                "missing": missing, "review_flags": review,
            })
        visits.sort(key=lambda visit: visit["elapsed_days"])
        coverage["visits"] += len(visits)
        coverage["predicted_volumes"] += len(visits)
        coverage["core_lab_serial_ftv"] += sum(1 for v in visits if "core_lab_serial_ftv" in v["endpoints"])
        coverage["baseline_reference_visits"] += sum(1 for v in visits if v["spatial_comparison"])
        if reference is None:
            if patient not in source.get("missing_manual_mask", []):
                raise ValueError(f"{patient}: baseline reference is absent without an inventory reason")
            coverage["missing_expert_reference"].append(patient)
        study = next((s for s in trajectory_result.get("studies", []) if s["study"] == FTV_STUDY), None)
        if study is None:
            raise ValueError("Measured FTV study is absent from the trajectory stage")
        arm = subject.get("arm")
        baseline = next((v["endpoints"]["core_lab_serial_ftv"]["value"] for v in visits
                         if v["elapsed_days"] == 0), None)
        if arm not in study["models"]:
            raise ValueError(f"{patient}: no fitted model for arm {arm!r}")
        points = tumor_trajectories.project(study, arm, baseline)
        forecast = {
            "endpoint_id": "core_lab_serial_ftv", "model_stage": trajectory_key,
            "model_study": study["study"], "arm": arm,
            "baseline_input": {"endpoint_id": "core_lab_serial_ftv", "value": baseline, "day": 0},
            "prediction_cutoff_day": 0,
            "membership": "held_out" if tumor_trajectories.fraction_in_validation(study["study"], patient) else "training",
            "supported_time_range": [0, study["models"][arm]["maximum_observed_time"]],
            "abstained": not points, "abstention_reason": None if points else "baseline_outside_fitted_support",
            "points": points,
        }
        timelines.append({
            "patient_id": patient, "baseline_origin": "documented_baseline_mri",
            "baseline_day": baseline_day, "visits": visits, "forecast": forecast,
        })
    regression = {}
    ftv = next((s for s in trajectory_result.get("studies", []) if s["study"] == FTV_STUDY), None)
    if ftv:
        regression = {"training_patients": ftv["training_patients"],
                      "validation_patients": ftv["validation_patients"],
                      "scored_patients": ftv["scored_patients"],
                      "kinetic_MAE": ftv.get("kinetic_MAE"),
                      "patient_mean_MAE": ftv.get("patient_mean_MAE"),
                      "unchanged_baseline_MAE": ftv.get("unchanged_baseline_MAE")}
    return {"schema_version": 1, "clinical_release": False, "scope": "predicted MRI anatomy and measured core-lab FTV",
            "model": predicted.get("model"), "coverage": coverage, "patients": timelines,
            "forecast_regression": regression}


def publish(imaging_dir, trajectory_result, trajectory_key, cohort_path, comparison_path,
            source_path, source_root, out):
    source = read_json(Path(source_path))
    comparison = read_json(Path(comparison_path))
    verify_inventory(source_root, source)
    if comparison.get("source", {}).get("dataset") != source.get("dataset"):
        raise ValueError("Spatial comparison and source inventory refer to different releases")
    predicted = read_json(Path(imaging_dir) / "predicted-volumes.json")
    inputs = read_json(Path(imaging_dir) / "inputs.json")
    cohort = read_json(Path(cohort_path))
    payload = build_timeline(predicted, inputs, cohort, comparison, source, source_root,
                             trajectory_result, trajectory_key)
    write_json(Path(out) / "patient-timelines.json", payload)
    return {"status": "complete", "clinical_release": False, **payload["coverage"]}
