"""Fit treatment-period MRI trajectories and score baseline-only forecasts on held-out patients."""
from collections import Counter
import hashlib
import math
import numpy as np
from scipy.optimize import least_squares
from sklearn.linear_model import Ridge


def fraction_in_validation(study, patient):
    digest = hashlib.sha256(f"{study}/{patient}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % 5 == 0


def design(t, knots, baseline, center):
    # Integrate each interval's constant log-size velocity up to time t.
    accumulated = np.clip(t - knots[:-1], 0, np.diff(knots)) / np.diff(knots)
    return np.r_[accumulated, accumulated * (math.log1p(baseline) - center)]


def kinetic_size(time, baseline, horizon, shrinking_fraction, decay, growth):
    """Superpose shrinking and growing contributions to the measured burden."""
    t = np.asarray(time) / horizon
    return baseline * (shrinking_fraction * np.exp(-decay * t) + (1 - shrinking_fraction) * np.exp(growth * t))


def fit_kinetics(cases, horizon):
    times, bases, targets, weights = [], [], [], []
    for visits in cases:
        followup = [(t, v) for t, v in visits if 0 < t <= horizon]
        for t, v in followup:
            times.append(t)
            bases.append(visits[0][1])
            targets.append(math.log1p(v))
            weights.append(1 / math.sqrt(len(followup)))
    times, bases, targets, weights = map(np.array, (times, bases, targets, weights))
    def residual(parameters):
        prediction = kinetic_size(times, bases, horizon, *parameters)
        return weights * (np.log1p(prediction) - targets)
    starts = ((0.25, 1, 0.2), (0.75, 4, 0.8), (0.95, 1, 2))
    fits = [least_squares(residual, initial, bounds=([0, 0, 0], [1, 20, 8])) for initial in starts]
    best = min((fit for fit in fits if fit.success), key=lambda fit: fit.cost)
    return {"horizon": float(horizon), "shrinking_fraction": float(best.x[0]),
            "decay": float(best.x[1]), "growth": float(best.x[2])}


def project(report, arm, base):
    """Apply a frozen trial response law only on its observed arm, baseline and time support."""
    model = report["models"].get(arm)
    if not model or not model["baseline_range"][0] <= base <= model["baseline_range"][1]:
        return []
    knots = np.array(report["knots"])
    series = []
    for t in np.linspace(0, model["maximum_observed_time"], 31):
        state = math.log1p(base) + np.dot(design(t, knots, base, model["center"]), model["weights"])
        series.append({"time":float(t), "modeled_burden":math.expm1(max(0.,state)),
                       "kinetic_burden":float(kinetic_size(t, base, **model["kinetics"]))})
    return series


def fit_series(rows, *, study, knots, clock, measurement, unit):
    """Each subject has one measured baseline, a recorded arm and timestamped measurements."""
    knots = np.asarray(knots, dtype=float)
    if len(knots) < 2 or not np.isfinite(knots).all() or knots[0] != 0 or np.any(np.diff(knots) <= 0):
        raise ValueError("Invalid trajectory grid")
    subjects, seen = {}, set()
    for row in rows:
        patient, arm = row["patient"], row["arm"]
        if not patient or not arm or patient in seen:
            raise ValueError("A unique patient and treatment context are required")
        seen.add(patient)
        visits = sorted(row["visits"])
        if (len({t for t, _ in visits}) != len(visits) or
                any(not math.isfinite(t) or not math.isfinite(v) or t < 0 or v < 0 for t, v in visits)):
            raise ValueError("Invalid measured time or burden")
        if visits and visits[0][0] == 0 and visits[0][1] > 0:
            subjects[patient] = (arm, visits)
    train = {p: v for p, v in subjects.items() if not fraction_in_validation(study, p)}
    models, predictions, errors = {}, [], []
    arm_errors = {}
    pooled = None
    for arm in [None, *sorted({v[0] for v in train.values()})]:
        cases = [v for a, v in train.values() if (arm is None or a == arm) and any(0 < t <= knots[-1] for t, _ in v)]
        if len(cases) < 5:
            continue
        center = float(np.mean([math.log1p(v[0][1]) for v in cases]))
        x, y, weights = [], [], []
        for visits in cases:
            base = visits[0][1]
            measured = [(t, v) for t, v in visits if 0 < t <= knots[-1]]
            for t, size in measured:
                x.append(design(t, knots, base, center))
                y.append(math.log1p(size) - math.log1p(base))
                weights.append(1 / len(measured))
        coef = Ridge(alpha=1.0, fit_intercept=False).fit(x, y, sample_weight=weights).coef_
        fitted = {"training_patients": len(cases), "center": center, "weights": coef.tolist(),
                       "maximum_observed_time": max(t for v in cases for t, _ in v if t <= knots[-1]),
                       "baseline_range": [min(v[0][1] for v in cases), max(v[0][1] for v in cases)]}
        if arm is None:
            pooled = fitted
        else:
            fitted["kinetics"] = fit_kinetics(cases, knots[-1])
            models[arm] = fitted
    for patient, (arm, visits) in sorted(subjects.items()):
        if patient in train:
            continue
        base = visits[0][1]
        model = models.get(arm)
        grid = []
        case_errors = []
        if model and model["baseline_range"][0] <= base <= model["baseline_range"][1]:
            times = sorted(set(np.linspace(0, knots[-1], 31).tolist()) | {t for t, _ in visits})
            observed = dict(visits)
            for t in times:
                if t > model["maximum_observed_time"]:
                    continue
                log_size = max(0., math.log1p(base) + np.dot(design(t, knots, base, model["center"]), model["weights"]))
                predicted = math.expm1(log_size)
                kinetic = float(kinetic_size(t, base, **model["kinetics"]))
                grid.append({"time": t, "modeled_burden": predicted, "kinetic_burden": kinetic})
                if t in observed and t > 0:
                    pooled_change = np.dot(design(t, knots, base, pooled["center"]), pooled["weights"])
                    pooled_size = math.expm1(max(0., math.log1p(base) + pooled_change))
                    case_errors.append([abs(predicted-observed[t]), abs(base-observed[t]),
                                        abs(pooled_size-observed[t]), abs(kinetic-observed[t])])
        if case_errors:
            patient_errors = np.mean(case_errors, axis=0)
            errors.append(patient_errors)
            arm_errors.setdefault(arm, []).append(patient_errors)
        predictions.append({"patient": patient, "arm": arm, "measured_visits": visits, "modeled_series": grid,
                            "status": "forecast" if grid else "outside_training_support"})
    mae = np.mean(errors, axis=0).tolist() if errors else [None] * 4
    return {"study": study, "measurement": measurement, "unit": unit, "clock": clock, "knots": knots.tolist(),
            "enrolled_rows": len(rows), "usable_baseline_patients": len(subjects), "training_patients": len(train),
            "validation_patients": len(predictions), "scored_patients": len(errors), "models": models,
            "patient_mean_MAE": mae[0], "unchanged_baseline_MAE": mae[1], "pooled_arm_MAE": mae[2],
            "kinetic_MAE": mae[3],
            "validation_by_arm": {arm: {"scored_patients": len(values),
                "patient_mean_MAE": float(np.mean(values, axis=0)[0]),
                "unchanged_baseline_MAE": float(np.mean(values, axis=0)[1]),
                "pooled_arm_MAE": float(np.mean(values, axis=0)[2]),
                "kinetic_MAE": float(np.mean(values, axis=0)[3])}
                for arm, values in arm_errors.items()},
            "pooled_model": pooled}, predictions


def event_curve(rows):
    """Estimate cumulative first-event incidence under independent right censoring (no competing events)."""
    times, events = Counter(), Counter()
    seen = set()
    for row in rows:
        patient, day, event = row["patient"], row["day"], row["event"]
        if (patient in seen or not patient or type(event) is not bool or type(day) not in (int, float)
                or not math.isfinite(day) or day < 0):
            raise ValueError("Require one observed first-event or last-assessment time per patient")
        seen.add(patient)
        times[day] += 1
        events[day] += int(event)
    remaining, survival = len(rows), 1.
    curve = []
    for t in sorted(times):
        survival *= 1 - events[t] / remaining
        curve.append({"day": t, "at_risk": remaining, "events": events[t],
                      "censored": times[t] - events[t], "cumulative_risk": 1 - survival})
        remaining -= times[t]
    return curve
