"""Learn trial trajectories with fold-local Boltz/CellGemma teacher–student distillation."""
import argparse
from collections import Counter, defaultdict
from importlib.metadata import version
import json
import math
from pathlib import Path
import sys

import numpy as np
from sklearn.linear_model import Ridge

from onkorag.research.atomic_io import write_json
from onkorag.research.inference_gate import acquire_slot
from onkorag.workflows import tumor_trajectories as trajectory
from onkorag.workflows.bridge_store import Store, json_digest, read_json, verify_files
from onkorag.workflows.clinical_forecast import bootstrap
from onkorag.workflows.trajectory_harness import ffcd_cohort
from onkorag.workflows import trajectory_distillation, trajectory_pair


ROOT = Path(__file__).resolve().parents[3]
METHODS = ("persistence", "kinetic", "measured_ridge", "linear_augmented", "kinetic_augmented")


def development(cohort, folds, seed):
    """Partition identifiers before assessing any longitudinal values."""
    groups = defaultdict(list)
    held_out = 0
    exclusions = Counter()
    seen = set()
    for row in cohort["subjects"]:
        patient, arm = row["patient"], row["arm"]
        if not patient or not arm or patient in seen:
            raise ValueError("Missing or repeated trial identifier or arm")
        seen.add(patient)
        if trajectory.fraction_in_validation(cohort["study"], patient):
            held_out += 1
            continue
        visits = sorted(row["visits"])
        if (len({t for t, _ in visits}) != len(visits)
                or any(not math.isfinite(t) or not math.isfinite(v) or t < 0 or v < 0 for t, v in visits)):
            raise ValueError("Invalid measured time or burden")
        visits = [(t, v) for t, v in visits if t <= cohort["knots"][-1]]
        if not visits or visits[0][0] != 0 or visits[0][1] <= 0:
            exclusions["missing_positive_baseline"] += 1
        elif len(visits) < 2:
            exclusions["no_followup_within_horizon"] += 1
        else:
            groups[arm].append({"patient": patient, "arm": arm, "visits": visits})
    rows = []
    for arm in sorted(groups):
        members = sorted(groups[arm], key=lambda x: json_digest([seed, cohort["study"], x["patient"]]))
        for i, row in enumerate(members):
            rows.append({**row, "fold": i % folds})
    return rows, {"source_patients": len(seen), "original_holdout_reserved": held_out,
                  "development_excluded": dict(exclusions), "development_evaluable": len(rows)}


def train_visits(visits, scenario):
    if scenario == "observed_schedule":
        return visits
    if scenario != "sparse_training":
        raise ValueError("Unknown sampling scenario")
    # Keep baseline, every second follow-up and the last observed visit.
    return [visits[0], *(v for i, v in enumerate(visits[1:], 1) if i % 2 == 0 or i == len(visits) - 1)]


def fit_arm(rows, knots, scenario, spec, paired=None):
    series = [train_visits(row["visits"], scenario) for row in rows]
    teacher = trajectory.fit_kinetics(series, knots[-1])
    center = float(np.mean([math.log1p(visits[0][1]) for visits in series]))
    x_real, y_real, x_mid, y_linear, y_kinetic, weights, virtual = [], [], [], [], [], [], []
    for row, visits in zip(rows, series):
        base = visits[0][1]
        for (start, left), (end, right) in zip(visits, visits[1:]):
            mid = (start + end) / 2
            linear = (left + right) / 2
            kinetic = float(trajectory.kinetic_size(mid, base, **teacher))
            x_real.append(trajectory.design(end, knots, base, center))
            y_real.append(math.log1p(right) - math.log1p(base))
            x_mid.append(trajectory.design(mid, knots, base, center))
            y_linear.append(math.log1p(linear) - math.log1p(base))
            y_kinetic.append(math.log1p(kinetic) - math.log1p(base))
            weights.append(1 / (len(visits) - 1))
            virtual.append({"training_parent": row["patient"], "arm": row["arm"], "start": start, "end": end,
                            "time": mid, "linear": linear, "kinetic": kinetic})
    weights = np.asarray(weights)
    def ridge(x, y, w):
        return Ridge(alpha=spec["ridge_alpha"], fit_intercept=False).fit(x, y, sample_weight=w).coef_.tolist()
    coefs = {"measured_ridge": ridge(x_real, y_real, weights)}
    mix = spec["virtual_loss_fraction"]
    for name, targets in (("linear_augmented", y_linear), ("kinetic_augmented", y_kinetic)):
        coefs[name] = ridge(x_real + x_mid, y_real + targets, np.r_[(1 - mix) * weights, mix * weights])
    bases = [visits[0][1] for visits in series]
    model = {"center": center, "coefficients": coefs, "kinetics": teacher, "baseline_range": [min(bases), max(bases)],
            "last_time": max(visits[-1][0] for visits in series), "training_patients": len(rows),
            "measured_followups": len(x_real)}
    trajectory_distillation.distill(rows, series, paired or {}, model, virtual, spec)
    return model, virtual


def score_patient(row, knots, model):
    patient, base = row["patient"], row["visits"][0][1]
    if model is None:
        return [], "insufficient_arm_training"
    if not model["baseline_range"][0] <= base <= model["baseline_range"][1]:
        return [], "baseline_outside_training_range"
    records = []
    for t, observed in row["visits"][1:]:
        if t > model["last_time"]:
            continue
        x = trajectory.design(t, knots, base, model["center"])
        predictions = {name: math.expm1(max(0, math.log1p(base) + float(np.dot(x, coef))))
                       for name, coef in model["coefficients"].items()}
        predictions.update(persistence=base, kinetic=float(trajectory.kinetic_size(t, base, **model["kinetics"])))
        for name, params in model["students"].items():
            predictions[name] = trajectory_distillation.student_burden(
                params, t, base, model["center"], model["kinetics"]["horizon"])
        if any(not math.isfinite(v) or v < 0 for v in predictions.values()):
            raise ValueError("Invalid burden prediction")
        records.append({"patient": patient, "arm": row["arm"], "time": t, "measured": observed,
                        "observed_fractional_change": (observed-base)/base,
                        "student_fractional_change": (predictions["neural_distilled"]-base)/base, **predictions})
    return records, None if records else "no_supported_followup"


def load_cohort(key, source):
    return ffcd_cohort(source) if key == "ffcd" else read_json(source)


def run_trial(key, source, spec, out, paired=None):
    cohort = load_cohort(key, source)
    if key != "ffcd" and (cohort["evidence_class"] != "measured" or cohort["clinical_release"] is not False):
        raise ValueError("Expected measured research-only FTV trajectories")
    rows, counts = development(cohort, spec["folds"], spec["seed"])
    paired = paired or {}
    arms = {r["patient"]: r["arm"] for r in rows}
    if any(p not in arms or info["arm"] != arms[p] or info["study"] != cohort["study"] for p, info in paired.items()):
        raise ValueError("Molecular pair does not match the development participant, study and arm")
    knots = np.asarray(cohort["knots"], dtype=float)
    write_json(out / "development-folds.json", {"clinical_release": False,
               "patients": [{k: row[k] for k in ("patient", "arm", "fold")} for row in rows]})
    summaries = {}
    for scenario in spec["scenarios"]:
        measured, virtual, fits, errors, abstentions = [], [], [], [], {}
        for fold in range(spec["folds"]):
            train_by_arm = defaultdict(list)
            for row in rows:
                if row["fold"] != fold:
                    train_by_arm[row["arm"]].append(row)
            models = {}
            for arm, training in sorted(train_by_arm.items()):
                if len(training) < 5:
                    continue
                model, midpoints = fit_arm(training, knots, scenario, spec, paired)
                models[arm] = model
                fits.append({"fold": fold, "arm": arm, **model})
                virtual.extend({"validation_fold": fold, **v} for v in midpoints)
            for row in rows:
                if row["fold"] != fold:
                    continue
                records, reason = score_patient(row, knots, models.get(row["arm"]))
                if reason:
                    abstentions[row["patient"]] = reason
                    continue
                measured.extend({"fold": fold, **r} for r in records)
                errors.append({"patient": row["patient"], "fold": fold, "arm": row["arm"],
                               "fractional_response_mae": float(np.mean([abs(r["observed_fractional_change"] -
                                   r["student_fractional_change"]) for r in records])),
                               **{name: float(np.mean([abs(r[name] - r["measured"]) for r in records]))
                                  for name in METHODS + trajectory_distillation.STUDENTS}})
        mae = {name: float(np.mean([r[name] for r in errors])) if errors else None
               for name in METHODS + trajectory_distillation.STUDENTS}
        gains = {other: bootstrap(errors, other, "kinetic_augmented", spec["bootstrap_draws"], spec["seed"])
                 for other in METHODS[:-1]} if errors else {}
        molecular_folds = {(m["fold"], m["arm"]) for m in fits if m["molecular_teacher"]["status"] == "fitted"}
        exposed = [r for r in errors if (r["fold"], r["arm"]) in molecular_folds]
        summaries[scenario] = {"patient_mean_mae": mae, "paired_gain_over_comparator": gains,
                               "molecular_teacher_arm_folds": len(molecular_folds),
                               "scored_under_molecular_distillation": len(exposed),
                               "gain_vs_kinetic_student": bootstrap(exposed, "neural_kinetic", "neural_distilled",
                                   spec["bootstrap_draws"], spec["seed"]) if len(exposed) >= 2 else None,
                               "student_fractional_response_mae": float(np.mean([r["fractional_response_mae"]
                                                                           for r in errors])) if errors else None,
                               "scored_patients": len(errors), "abstained_patients": len(abstentions),
                               "scored_measured_visits": len(measured),
                               "unscored_development_visits": sum(len(r["visits"])-1 for r in rows) - len(measured),
                               "training_virtual_times_across_folds": len(virtual)}
        write_json(out / (scenario + ".json"),
                   {"clinical_release": False, "scenario": scenario, "fits": fits, "virtual_training_only": virtual,
                    "measured_validation": measured, "patient_mae": errors, "abstentions": abstentions})
    # Require improvement beyond densification, the unaugmented learner AND its teacher.
    advance = all(summaries[s]["scored_patients"] > 1 and
                  all(summaries[s]["paired_gain_over_comparator"][m]["interval_95"][0] > 0
                      for m in ("linear_augmented", "measured_ridge", "kinetic")) for s in summaries)
    release = {"schema": "trajectory-student.v1", "clinical_release": False, "study": cohort["study"],
               "unit": cohort["unit"], "clock": cohort["clock"], "arms": {}}
    for arm in sorted(set(arms.values())):
        training = [r for r in rows if r["arm"] == arm]
        if len(training) >= 5:
            fit, _ = fit_arm(training, knots, "observed_schedule", spec, paired)
            release["arms"][arm] = {"weights": fit["students"]["neural_distilled"], "center": fit["center"],
                                    "baseline_range": fit["baseline_range"], "last_time": fit["last_time"],
                                    "horizon": fit["kinetics"]["horizon"], "training_patients": len(training),
                                    "teacher": "boltz_cellgemma" if fit["molecular_teacher"]["status"] == "fitted"
                                    else "kinetic"}
    write_json(out / "student.json", release)
    return {"clinical_release": False, "study": cohort["study"], "source_ref": cohort["source_ref"],
            "measurement": cohort["measurement"], "unit": cohort["unit"], "clock": cohort["clock"],
            "knots": knots.tolist(), **counts, "scenarios": summaries,
            "paired_development_patients": len(paired), "distillation_status": (
                "molecular_teacher_evaluated" if any(s["scored_under_molecular_distillation"]
                for s in summaries.values()) else "kinetic_only_awaiting_supported_molecular_training"),
            "source_censored_visits_excluded": cohort.get("left_censored_measurements_excluded", 0),
            "decision": "candidate_for_independent_study" if advance else "retain_comparators"}


def execute(command, state, selection, protocol=None):
    spec = read_json(protocol or ROOT / "config/longitudinal-augmentation.json")
    if selection != "all" and selection not in spec["studies"]:
        raise ValueError(f"Unknown study in augmentation protocol: {selection}")
    if spec["clinical_release"] is not False:
        raise ValueError("Expected a research-only protocol")
    store = Store(state)
    code = [Path(__file__), *(Path(__file__).with_name(name) for name in
            ("trajectory_harness.py", "tumor_trajectories.py", "clinical_forecast.py",
             "trajectory_pair.py", "trajectory_distillation.py"))]
    common = {"protocol": spec, "code": {p.name: store.digest(p) for p in code},
              "python": sys.version.split()[0], "runtime": {p: version(p) for p in ("numpy", "scipy", "scikit-learn")}}
    results = {}
    for name, input_spec in spec["studies"].items():
        if selection not in ("all", name):
            continue
        path = ROOT / input_spec["file"]
        identity = {**common, "study": name, "source_sha256": store.digest(path)}
        if identity["source_sha256"] != input_spec["sha256"]:
            raise ValueError(f"{name}: source checksum differs from the frozen protocol")
        pairs, incomplete = trajectory_pair.load_pairs(store.root, name, identity["source_sha256"])
        identity["paired_simulations"] = sorted(p["receipt_key"] for p in pairs.values())
        identity["incomplete_simulations"] = incomplete
        if command == "run":
            with acquire_slot(store.root / "locks" / name, slots=1):
                def produce(folder):
                    result = run_trial(name, path, spec, folder, pairs)
                    if store.digest(path) != identity["source_sha256"]:
                        raise ValueError("Trial source changed during execution")
                    return result
                artifact = store.stage(name, identity, produce)
                results[name] = {"status": "verified", "decision": artifact.result["decision"],
                                 "distillation": artifact.result["distillation_status"],
                                 "paired_patients": len(pairs),
                                 "result": str(artifact.directory / "result.json")}
        else:
            key = json_digest({"stage": name, "inputs": identity})
            folder = store.root / "stages" / name / key
            if not (folder / "receipt.json").exists():
                results[name] = {"status": "pending"}
                continue
            receipt = read_json(folder / "receipt.json")
            if receipt["inputs"] != identity or receipt["key"] != key or "result.json" not in receipt["files"]:
                raise ValueError("Invalid stage receipt")
            verify_files(folder, receipt["files"], store.digest)
            results[name] = {"status": "verified", "decision": read_json(folder / "result.json")["decision"],
                             "distillation": read_json(folder / "result.json")["distillation_status"],
                             "paired_patients": len(pairs),
                             "result": str(folder / "result.json")}
    ledger = read_json(ROOT / "exports/ispy2-controlled-access/cohort/eligibility-ledger.json")
    return {"clinical_release": False, "trials": results, "controlled_eligible_reported": ledger["eligible_patients"],
            "controlled_next_action": "audit_release" if ledger["eligible_patients"] else "await_linked_evidence"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "status"))
    parser.add_argument("--study", default="all", help="Study key in the selected protocol, or all")
    parser.add_argument("--protocol", type=Path, default=ROOT / "config/longitudinal-augmentation.json")
    parser.add_argument("--state", type=Path, default=ROOT / "experiments/longitudinal-augmentation")
    args = parser.parse_args(argv)
    print(json.dumps(execute(args.command, args.state, args.study, args.protocol), indent=2))


if __name__ == "__main__":
    main()
