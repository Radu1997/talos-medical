"""Verify DeepSeek development results against their measured trial sources."""
import argparse
import csv
import json
import math
from pathlib import Path

from onkorag.workflows import longitudinal_augmentation as experiment
from onkorag.workflows.bridge_store import read_json
from onkorag.workflows.trajectory_harness import ffcd_cohort


MANIFEST_COLUMNS = (
    "patient_id study_id specimen_id biopsy_date rna_assay rna_file rna_normalization "
    "imaging_study_uid visit_date volume_cm3 treatment_agent dose dose_unit treatment_start "
    "treatment_end outcome_type outcome_value source_record"
).split()


def intake(folder):
    ledger = read_json(folder / "eligibility-ledger.json")
    if ledger["clinical_release"] is not False:
        raise ValueError("Unexpected release classification")
    with (folder / "manifest.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        if next(reader, None) != MANIFEST_COLUMNS:
            raise ValueError("Controlled manifest schema changed")
        has_manifest = next(reader, None) is not None
    counts = [ledger[k] for k in ("controlled_patients_received", "patient_records_evaluated",
              "eligible_patients", "manifest_rows", "fhir_resources", "assigned_patients")]
    files = ("fhir.ndjson", "patient-split.ndjson", "patient-eligibility.ndjson")
    sizes = [(folder / name).stat().st_size for name in files]
    for name in (*files, "manifest.csv"):
        entry = ledger["artifacts"][name]
        if entry["clinical_release"] is not False:
            raise ValueError("Unexpected controlled artifact classification")
        counts.append(entry["count"])
    if any(type(n) is not int or n < 0 for n in counts):
        raise ValueError("Invalid intake counts")
    return {"state": "governed_audit_required" if has_manifest or any(sizes + counts) else "await_linked_evidence",
            "access_status_as_recorded": ledger["access_status"], "eligible_as_recorded": ledger["eligible_patients"]}


def audit_trial(name, folder, protocol, paired=None):
    paired = paired or {}
    source = experiment.ROOT / protocol["studies"][name]["file"]
    cohort = ffcd_cohort(source) if name == "ffcd" else read_json(source)
    rows, _ = experiment.development(cohort, protocol["folds"], protocol["seed"])
    people = {r["patient"]: r for r in rows}
    assignments = read_json(folder / "development-folds.json")["patients"]
    if assignments != [{k: r[k] for k in ("patient", "arm", "fold")} for r in rows]:
        raise ValueError("Published folds differ from source-derived assignment")
    results = {}
    for scenario in protocol["scenarios"]:
        evidence = read_json(folder / (scenario + ".json"))
        models = {(m["fold"], m["arm"]): m for m in evidence["fits"]}
        for (fold, arm), fit in models.items():
            head = fit["molecular_teacher"]
            eligible = {p["receipt_key"] for patient, p in paired.items()
                        if people[patient]["arm"] == arm and people[patient]["fold"] != fold}
            if head["paired_patients"] != len(eligible) or (head["status"] == "fitted"
                    and set(head["training_pairs"]) != eligible):
                raise ValueError("Molecular calibration receipt outside the arm training fold")
        expected_measured = {}
        expected_virtual = {}
        for r in rows:
            arm, patient, visits = r["arm"], r["patient"], r["visits"]
            base = visits[0][1]
            for fold in range(protocol["folds"]):
                fit = models.get((fold, arm))
                if fit is None:
                    if sum(x["arm"] == arm and x["fold"] != fold for x in rows) >= 5:
                        raise ValueError("Missing supported arm fit")
                    continue
                if fold == r["fold"]:
                    low, high = fit["baseline_range"]
                    if low <= base <= high:
                        expected_measured.update({(patient, t): v for t, v in visits[1:] if t <= fit["last_time"]})
                    continue
                schedule = experiment.train_visits(visits, scenario)
                for (start, left), (end, right) in zip(schedule, schedule[1:]):
                    mid = (start + end) / 2
                    kinetic = experiment.trajectory.kinetic_size(mid, base, **fit["kinetics"])
                    expected_virtual[fold, patient, start, end] = (mid, (left + right) / 2, kinetic)
        for entry in evidence["virtual_training_only"]:
            key = tuple(entry[k] for k in ("validation_fold", "training_parent", "start", "end"))
            expected = expected_virtual.pop(key, None)
            if expected is None or entry["arm"] != people[key[1]]["arm"] or not all(
                math.isclose(entry[k], v) for k, v in zip(("time", "linear", "kinetic"), expected)
            ):
                raise ValueError("Training midpoint provenance mismatch")
            fit = models[entry["validation_fold"], entry["arm"]]
            head, pair = fit["molecular_teacher"], paired.get(entry["training_parent"])
            modeled = experiment.trajectory_distillation.teacher_log_burden(
                entry["time"], entry["kinetic"], fit["kinetics"]["horizon"], head, pair)
            used = head["status"] == "fitted" and pair is not None
            if (not math.isclose(math.expm1(modeled), entry["teacher_burden"])
                    or entry["teacher_source"] != ("boltz_cellgemma" if used else "kinetic")
                    or entry["pair_receipt"] != (pair["receipt_key"] if used else None)):
                raise ValueError("Molecular teacher target mismatch")
        for entry in evidence["measured_validation"]:
            patient = people[entry["patient"]]
            measured = expected_measured.pop((entry["patient"], entry["time"]), None)
            if measured != entry["measured"] or (entry["fold"], entry["arm"]) != (patient["fold"], patient["arm"]):
                raise ValueError("Evaluation observation does not match the trial source and fold")
            fit = models[patient["fold"], patient["arm"]]
            for name_student, weights in fit["students"].items():
                prediction = experiment.trajectory_distillation.student_burden(
                    weights, entry["time"], patient["visits"][0][1], fit["center"], fit["kinetics"]["horizon"])
                if not math.isclose(prediction, entry[name_student]):
                    raise ValueError("Frozen student prediction mismatch")
        if expected_measured or expected_virtual:
            raise ValueError("Missing source-supported observation or training midpoint")
        results[scenario] = {"measured_visits_verified": len(evidence["measured_validation"]),
                             "training_midpoints_verified": len(evidence["virtual_training_only"])}
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=experiment.ROOT / "experiments/longitudinal-augmentation")
    parser.add_argument("--protocol", type=Path, default=experiment.ROOT / "config/longitudinal-augmentation.json")
    args = parser.parse_args(argv)
    status = experiment.execute("status", args.state, "all", args.protocol)
    protocol = read_json(args.protocol)
    report = {"clinical_release": False,
              "controlled_intake": intake(experiment.ROOT / "exports/ispy2-controlled-access/cohort"), "workers": {}}
    for name, result in status["trials"].items():
        if result["status"] == "verified":
            pairs, _ = experiment.trajectory_pair.load_pairs(args.state, name, protocol["studies"][name]["sha256"])
            report["workers"][name] = {**result, "audit": audit_trial(name, Path(result["result"]).parent, protocol, pairs)}
        else:
            report["workers"][name] = result
    print(json.dumps(report, indent=2))
    return int(any(r["status"] != "verified" for r in report["workers"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
