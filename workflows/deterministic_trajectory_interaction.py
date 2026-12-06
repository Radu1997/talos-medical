"""Deterministic trajectory interpolation and four-arm drug-response generator."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/deterministic-trajectory-interaction"
FTV = ROOT / "data/trajectory-sources/serial-cohorts/ispy1-ftv.json"
ISPY2 = ROOT / "experiments/ispy2-trajectory-interactions/linkage/coverage.json"
FIXTURE_V0 = 10.0
FIXTURE_DAYS = 2.0
FIXTURE_RATES = {"vehicle": 0.0, "A": 0.1, "B": 0.05, "A+B": 0.15}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def write_lines(path, rows):
    path.write_text("".join(canonical(row) + "\n" for row in rows), encoding="utf-8")


def load(path):
    return json.loads(Path(path).read_bytes())


def rate_integral(rates, start, end):
    total = 0.0
    for left, right, rate in rates:
        lo, hi = max(start, left), min(end, right)
        if hi > lo:
            total += rate * (hi - lo)
    return total


def bridge(v0, v1, t0, t1, time, rates=()):
    if time == t0:
        return v0
    if time == t1:
        return v1
    if not (t0 < time < t1) or t1 <= t0:
        raise ValueError("bridge time must lie strictly inside the interval")
    u = (time - t0) / (t1 - t0)
    linear = (1 - u) * v0 + u * v1
    total = rate_integral(rates, t0, t1)
    return linear * math.exp(rate_integral(rates, t0, time) - u * total)


def four_arm(days=FIXTURE_DAYS):
    return {arm: FIXTURE_V0 * math.exp(-rate * days) for arm, rate in FIXTURE_RATES.items()}


def inventory():
    source = load(FTV)
    subjects = source["subjects"]
    development = [row for row in subjects if _development(row["patient"], source["study"])]
    holdout = [row for row in subjects if not _development(row["patient"], source["study"])]
    ispy2 = load(ISPY2) if ISPY2.is_file() else {}
    cbioportal = {}
    for directory in sorted((ROOT / "data/cbioportal-cohorts").glob("*/manifest.json")):
        manifest = load(directory)
        cbioportal[directory.parent.name] = manifest.get("patients", 0)
    return {
        "clinical_release": False,
        "source": {"path": str(FTV.relative_to(ROOT)), "sha256": digest(source)},
        "ispy1": {"patients": len(subjects), "development": len(development), "reserved": len(holdout)},
        "ispy2": {"linked_patients": ispy2.get("radiomic_overlap_with_vc", 0),
                  "clock": ispy2.get("clock"), "unit": ispy2.get("unit")},
        "cbioportal_patients": cbioportal,
        "molecular_conditions": 0,
        "true_same_person_joins": 0,
        "fixture_scenarios": 1,
        "real_interpolation_scenarios": 1,
        "cross_cohort_composites": 0,
        "exclusions": ["no patient-linked molecular receipt", "no same-person join",
                       "no measured factorial viability release"],
        "blocked": ["molecular branch", "measured factorial contrast"],
    }


def _development(patient, study):
    return int.from_bytes(hashlib.sha256(f"{study}/{patient}".encode()).digest()[:8], "big") % 5 != 0


def fixture_rows():
    values = four_arm()
    scenario = {
        "scenario_id": digest({"kind": "manufactured-four-arm", "rates": FIXTURE_RATES}),
        "identity": "manufactured", "same_patient": False, "split": "fixture",
        "disease": "breast", "regimen": "manufactured-four-arm",
        "source_parent_ids": {"trajectory": None, "molecular": None},
        "model_receipts": [], "coefficient_source": "fixture constants",
        "exposures": "manufactured constant exposure", "allele": None, "assay": None,
        "model_use_permissions": "assumption_only",
        "complete_synthetic_scenario": True, "molecular_receipts_complete": False,
        "measured_factorial_complete": False, "eligible_for_training": False,
        "safety_endpoint_status": "not_evaluated",
    }
    timeline = []
    for arm in ("vehicle", "A", "B", "A+B"):
        for day in (0.0, 1.0, 2.0):
            timeline.append({
                "scenario": scenario["scenario_id"], "arm": arm, "time": day,
                "time_origin": "baseline", "time_unit": "day", "stage": "forward_simulation",
                "evidence_type": "assumed", "burden": FIXTURE_V0 * math.exp(-FIXTURE_RATES[arm] * day),
                "burden_unit": "cm3", "uses_future_anchor": False,
                "prediction_cutoff": 0.0, "missing_reason": None,
                "concentrations": None, "effects": None, "injury": None, "exposure_events": [],
            })
    contrast = {
        "scenario": scenario["scenario_id"], "time": 2.0, "time_unit": "day",
        "endpoint": "model-derived relative burden", "reference": "independent action",
        "vehicle": values["vehicle"], "A": values["A"], "B": values["B"], "A+B": values["A+B"],
        "ratio_A": values["A"] / values["vehicle"], "ratio_B": values["B"] / values["vehicle"],
        "ratio_AB": values["A+B"] / values["vehicle"],
        "interaction": values["A+B"] / values["vehicle"] - (values["A"] / values["vehicle"]) * (values["B"] / values["vehicle"]),
        "evidence_status": "assumption_only", "replicates": 0,
    }
    return scenario, timeline, contrast


def interpolation_rows():
    source = load(FTV)
    for patient in source["subjects"]:
        if not _development(patient["patient"], source["study"]):
            continue
        visits = sorted((int(t), float(v)) for t, v in patient["visits"])
        for (t0, v0), (t1, v1) in zip(visits, visits[1:]):
            if t1 - t0 >= 2:
                scenario = {
                    "scenario_id": digest({"kind": "measured-interpolation", "patient": patient["patient"], "t0": t0, "t1": t1}),
                    "identity": "single_parent", "same_patient": True, "split": "development",
                    "disease": source["disease"], "regimen": patient["arm"],
                    "source_parent_ids": {"trajectory": patient["patient"], "molecular": None},
                    "model_receipts": [], "coefficient_source": None,
                    "exposures": "not_modeled", "allele": None, "assay": None,
                    "model_use_permissions": "none",
                    "complete_synthetic_scenario": True, "molecular_receipts_complete": False,
                    "measured_factorial_complete": False, "eligible_for_training": False,
                    "safety_endpoint_status": "not_evaluated",
                }
                timeline = []
                for day in range(t0, t1 + 1):
                    measured = day in (t0, t1)
                    timeline.append({
                        "scenario": scenario["scenario_id"], "arm": patient["arm"], "time": float(day),
                        "time_origin": "baseline", "time_unit": "day", "stage": "retrospective_interpolation",
                        "evidence_type": "measured" if measured else "interpolated",
                        "burden": v0 if day == t0 else v1 if day == t1 else bridge(v0, v1, t0, t1, day),
                        "burden_unit": source["unit"], "uses_future_anchor": not measured,
                        "prediction_cutoff": float(t0), "missing_reason": None,
                        "concentrations": None, "effects": None, "injury": None, "exposure_events": [],
                    })
                return scenario, timeline, (t0, v0, t1, v1)
    raise RuntimeError("no eligible interpolation interval")


def build(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    inv = inventory()
    fixture, timeline, contrast = fixture_rows()
    real, real_timeline, anchors = interpolation_rows()
    scenarios = [fixture, real]
    rows = timeline + real_timeline
    verification = {
        "clinical_release": False,
        "inventory_sha256": digest(inv),
        "scenario_count": len(scenarios),
        "timeline_rows": len(rows),
        "fixture_values": four_arm(),
        "fixture_expected": {"vehicle": 10.0, "A": 8.1873, "B": 9.0484, "A+B": 7.4082},
        "fixture_interaction": contrast["interaction"],
        "interpolation_anchor": anchors,
        "interpolation_bridge_day": bridge(16.0, 4.0, 0.0, 4.0, 2.0, [(0.0, 2.0, -math.log(2.0))]),
        "interpolation_linear_day": 10.0,
        "blocked": ["molecular receipts", "measured factorial contrast"],
        "deterministic": True,
    }
    (directory / "inventory.json").write_text(json.dumps(inv, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_lines(directory / "scenarios.jsonl", scenarios)
    write_lines(directory / "timeline.jsonl", rows)
    write_lines(directory / "contrasts.jsonl", [contrast])
    (directory / "verification.json").write_text(json.dumps(verification, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inventory", "generate", "verify"))
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    if args.command == "inventory":
        inv = inventory()
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "inventory.json").write_text(json.dumps(inv, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(inv, indent=2))
    elif args.command == "generate":
        build(args.out)
        print(json.dumps({"output": str(args.out), "files": sorted(p.name for p in args.out.iterdir())}, indent=2))
    else:
        first = Path(tempfile.mkdtemp(prefix="deterministic-a-"))
        second = Path(tempfile.mkdtemp(prefix="deterministic-b-"))
        try:
            build(first)
            build(second)
            names = ("inventory.json", "scenarios.jsonl", "timeline.jsonl", "contrasts.jsonl", "verification.json")
            mismatch = [name for name in names if (first / name).read_bytes() != (second / name).read_bytes()]
            if mismatch:
                raise SystemExit("non-deterministic outputs: " + ", ".join(mismatch))
            print(json.dumps({"deterministic": True, "files": list(names)}, indent=2))
        finally:
            shutil.rmtree(first, ignore_errors=True)
            shutil.rmtree(second, ignore_errors=True)


if __name__ == "__main__":
    main()
