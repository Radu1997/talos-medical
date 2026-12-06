"""Baseline-clinical adjustment to the frozen measured-FTV kinetic forecast."""
from __future__ import annotations

import math

import numpy as np
from sklearn.linear_model import Ridge

from onkorag.workflows.tumor_trajectories import fraction_in_validation, kinetic_size

STUDY = "I-SPY1 UCSF FTVpe 70%"
HORIZON = 210.0


def patient_cases(cohort, clinical):
    cases = {}
    for subject in cohort["subjects"]:
        patient = subject["patient"]
        row = clinical.get(patient)
        if row is None:
            continue
        visits = sorted(subject["visits"])
        if not visits or visits[0][0] != 0 or visits[0][1] <= 0:
            continue
        cases[patient] = {
            "patient": patient, "arm": subject["arm"], "visits": visits,
            "baseline": float(visits[0][1]),
            "age": float(row["age"]), "er": int(row["erpos"]),
            "pgr": int(row["pgrpos"]), "her2": int(row["her2mostpos"]),
        }
    return cases


def design(t, case, means):
    tn = float(t) / HORIZON
    age = (case["age"] - means["age"]) / means["age_sd"]
    base = math.log1p(case["baseline"]) - means["log_base"]
    return np.array([
        tn, tn * tn,
        age * tn, (case["er"] - means["er"]) * tn,
        (case["pgr"] - means["pgr"]) * tn, (case["her2"] - means["her2"]) * tn,
        base * tn,
    ])


def fit(cases, model, alpha=1.0):
    training = [c for c in cases.values()
                if not fraction_in_validation(STUDY, c["patient"])
                and model["baseline_range"][0] <= c["baseline"] <= model["baseline_range"][1]]
    means = {
        "age": float(np.mean([c["age"] for c in training])),
        "age_sd": float(np.std([c["age"] for c in training], ddof=1)),
        "er": float(np.mean([c["er"] for c in training])),
        "pgr": float(np.mean([c["pgr"] for c in training])),
        "her2": float(np.mean([c["her2"] for c in training])),
        "log_base": float(np.mean([math.log1p(c["baseline"]) for c in training])),
    }
    rows, targets = [], []
    for case in training:
        for t, value in case["visits"]:
            if not 0 < t <= model["maximum_observed_time"]:
                continue
            base = kinetic_size(t, case["baseline"], **model["kinetics"])
            if base <= 0:
                continue
            rows.append(design(t, case, means))
            targets.append(math.log1p(value) - math.log1p(base))
    if len(rows) < 10:
        raise ValueError("Not enough training follow-up visits for the clinical adjustment")
    ridge = Ridge(alpha=alpha, fit_intercept=False).fit(np.vstack(rows), np.array(targets))
    return {"means": means, "weights": ridge.coef_.tolist(), "training_patients": len(training),
            "training_visits": len(rows), "alpha": alpha}


def predict(case, t, model, adjustment):
    base = kinetic_size(t, case["baseline"], **model["kinetics"])
    if base <= 0:
        return 0.0
    value = math.log1p(base) + float(np.dot(design(t, case, adjustment["means"]), adjustment["weights"]))
    return max(0.0, math.expm1(value))


def evaluate(cases, model, adjustment):
    rows = []
    for case in cases.values():
        if not fraction_in_validation(STUDY, case["patient"]):
            continue
        if not (model["baseline_range"][0] <= case["baseline"] <= model["baseline_range"][1]):
            continue
        follow = [(t, value) for t, value in case["visits"] if 0 < t <= model["maximum_observed_time"]]
        if not follow:
            continue
        errors = {"persistence": [], "kinetic": [], "clinical": []}
        for t, value in follow:
            kinetic = kinetic_size(t, case["baseline"], **model["kinetics"])
            errors["persistence"].append(abs(case["baseline"] - value))
            errors["kinetic"].append(abs(kinetic - value))
            errors["clinical"].append(abs(predict(case, t, model, adjustment) - value))
        rows.append({"patient": case["patient"], "baseline_cc": case["baseline"],
                     "visits": len(follow),
                     "persistence_mae": float(np.mean(errors["persistence"])),
                     "kinetic_mae": float(np.mean(errors["kinetic"])),
                     "clinical_mae": float(np.mean(errors["clinical"]))})
    return rows


def bootstrap(rows, left, right, draws=10000, seed=20261203):
    rng = np.random.default_rng(seed)
    differences = np.array([row[left] - row[right] for row in rows])
    samples = rng.choice(differences, size=(draws, len(differences)), replace=True).mean(axis=1)
    return {"mean": float(differences.mean()),
            "interval_95": [float(np.percentile(samples, 2.5)), float(np.percentile(samples, 97.5))]}
