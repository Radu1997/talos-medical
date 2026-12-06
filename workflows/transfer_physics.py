"""Fit an empirical tumor growth/response law on source patients and freeze it for external replay."""
from collections import Counter
import hashlib
import math

import numpy as np
from sklearn.linear_model import Ridge

from onkorag.workflows.bridge_store import json_digest


MODEL = "growth_drug_interaction"
COMPARATORS = ("source_mean", "regimen_mean", "growth_persistence", "pooled_growth")


def _positive(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be finite and positive")
    return float(value)


def _patients(rows):
    rows = list(rows)
    seen = set()
    for row in rows:
        patient = row["patient"]
        if not isinstance(patient, str) or not patient.strip() or patient in seen:
            raise ValueError("Expected one episode per unique canonical patient")
        seen.add(patient)
    return sorted(rows, key=lambda row: row["patient"])


def _patient_id(patient):
    return hashlib.sha256(patient.encode("utf-8")).hexdigest()


def _eligible(row):
    names = row["eligible_regimens"]
    if (not isinstance(names, list) or
            any(not isinstance(name, str) or not name.strip() for name in names) or
            len(set(names)) != len(names)):
        raise ValueError("eligible_regimens must list distinct regimen identifiers")
    return sorted(names)


def _state(row, horizon):
    prior = _positive(row["prior_burden"], "prior_burden")
    baseline = _positive(row["baseline_burden"], "baseline_burden")
    interval = _positive(row["pre_days"], "pre_days")
    log_size = math.log1p(baseline)
    growth = (log_size - math.log1p(prior)) * horizon / interval
    if not math.isfinite(growth):
        raise ValueError("Pretreatment growth is outside numeric range")
    return [log_size, growth]


def _observed(row):
    after = row["followup_burden"]
    if type(after) not in (int, float) or not math.isfinite(after) or after < 0:
        raise ValueError("followup_burden must be finite and nonnegative")
    days = _positive(row["followup_days"], "followup_days")
    return math.log1p(after) - math.log1p(_positive(row["baseline_burden"], "baseline_burden")), days


def _cross(a, b, point):
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])


def _hull(states):
    """Convex support of the standardized log-size and prior growth observed under one regimen."""
    points = sorted(set(map(tuple, states)))
    if len(points) == 1:
        return [list(points[0])]

    def boundary(ordered):
        vertices = []
        for point in ordered:
            while len(vertices) >= 2 and _cross(vertices[-2], vertices[-1], point) <= 0:
                vertices.pop()
            vertices.append(point)
        return vertices

    return [list(p) for p in boundary(points)[:-1] + boundary(reversed(points))[:-1]]


def _inside(point, hull):
    # Degenerate source supports (a point or segment) occur with small measured cohorts.
    tol = 1e-8
    if len(hull) == 1:
        return np.linalg.norm(point - hull[0]) <= tol
    if len(hull) == 2:
        a, b = map(np.asarray, hull)
        edge = b - a
        t = np.clip(np.dot(point - a, edge) / np.dot(edge, edge), 0.0, 1.0)
        return np.linalg.norm(point - (a + t * edge)) <= tol
    return all(_cross(hull[i-1], b, point) >= -tol * max(1.0, math.dist(hull[i-1], b))
               for i, b in enumerate(hull))


def _design(state, arm, arms):
    """Shared baseline coefficients and an intercept and two interactions for each regimen."""
    row = np.zeros(2 + 3 * len(arms))
    row[:2] = state
    at = 2 + 3 * arms.index(arm)
    row[at:at + 3] = [1.0, *state]
    return row


def _fit(design, target, alpha):
    model = Ridge(alpha=alpha, solver="svd").fit(design, target)
    return {"intercept": float(model.intercept_), "weights": model.coef_.tolist()}


def fit_source(rows, *, min_patients=3, ridge=1.0, horizon_days=30.0):
    """Learn a discrete growth law for log(1 + volume / 1 mm³) using source outcomes only.

    Outcome = prior log growth + a fitted correction for log size, prior growth,
    and their interactions with the observed regimen. Rates are expressed per
    fixed horizon. The coefficients describe associations on the source support.
    """
    horizon = _positive(horizon_days, "horizon_days")
    alpha = _positive(ridge, "ridge")
    if type(min_patients) is not int or min_patients < 2:
        raise ValueError("min_patients must be an integer >= 2 per supporting regimen")
    rows = _patients(rows)
    for row in rows:
        if row["regimen"] not in _eligible(row):
            raise ValueError("The recorded source regimen must be among the predecision candidates")
    counts = Counter(row["regimen"] for row in rows)
    if not counts or max(counts.values()) < min_patients:
        raise ValueError("Too few independent source patients for any regimen")
    arms = sorted(counts)
    raw = np.array([_state(row, horizon) for row in rows])
    center, scale = raw.mean(axis=0), raw.std(axis=0)
    # Treat roundoff around a constant covariate as a constant.
    scale[scale <= 1e-12] = 1.0
    states = (raw - center) / scale
    observations = [_observed(row) for row in rows]
    post = np.array([delta * horizon / days for delta, days in observations])
    if not np.all(np.isfinite(post)):
        raise ValueError("Observed growth is outside numeric range")
    correction = post - raw[:, 1]
    labels = np.array([row["regimen"] for row in rows])
    design = [_design(state, arm, arms) for state, arm in zip(states, labels)]
    frozen = {
        "schema": "tumor-growth-transfer.v1", "horizon_days": horizon, "ridge": alpha,
        "min_patients": min_patients, "source_patients": len(rows),
        "source_patient_hashes": sorted(_patient_id(row["patient"]) for row in rows),
        "regimens": arms, "reference_volume_mm3": 1.0, "transform": "log1p(volume_mm3 / reference_volume_mm3)",
        "state_order": ["log1p_baseline_volume", "prior_log1p_growth_per_horizon"],
        "center": center.tolist(), "scale": scale.tolist(),
        "regimen_support": {a: {"patients": counts[a], "state_hull": _hull(states[labels == a])} for a in arms},
        "source_mean": float(post.mean()), "regimen_mean": {a: float(post[labels == a].mean()) for a in arms},
        "pooled_growth": _fit(states, correction, alpha), MODEL: _fit(design, correction, alpha),
    }
    return {**frozen, "model_sha256": json_digest(frozen)}


def _verify(model, rows):
    if model.get("schema") != "tumor-growth-transfer.v1" or model.get("model_sha256") != json_digest(
            {k: v for k, v in model.items() if k != "model_sha256"}):
        raise ValueError("Unrecognized or changed frozen model")
    seen = set(model["source_patient_hashes"])
    if any(_patient_id(row["patient"]) in seen for row in rows):
        raise ValueError("Source and validation patients overlap")


def _linear(weights, state):
    return float(weights["intercept"] + np.dot(weights["weights"], state))


def _predict(model, row):
    # This function reads only the patient ID, baseline history and predecision eligible set.
    raw = _state(row, model["horizon_days"])
    state = (np.array(raw) - model["center"]) / model["scale"]
    candidates = []
    for arm in _eligible(row):
        ref = model["regimen_support"].get(arm)
        why = None
        change = burden = rate = None
        if ref is None or ref["patients"] < model["min_patients"]:
            why = "insufficient_source_patients"
        elif not _inside(state, ref["state_hull"]):
            why = "outside_regimen_source_support"
        else:
            rate = raw[1] + _linear(model[MODEL], _design(state, arm, model["regimens"]))
            unconstrained = raw[0] + rate
            if not math.isfinite(unconstrained) or unconstrained > 709.0:
                why, rate = "outside_numeric_range", None
            else:
                log_volume = max(0.0, unconstrained)
                change, burden = log_volume - raw[0], math.expm1(log_volume)
        candidates.append({"regimen": arm, "supported": why is None, "reason": why,
                           "slope_per_horizon": rate, "predicted_log_change": change, "predicted_burden_mm3": burden})
    candidates.sort(key=lambda c: (not c["supported"], c["predicted_log_change"] or 0.0, c["regimen"]))
    complete = bool(candidates) and all(c["supported"] for c in candidates)
    why = None
    if len(candidates) < 2:
        why = "fewer_than_two_eligible_regimens"
    elif not complete:
        why = "incomplete_candidate_support"
    elif math.isclose(candidates[0]["predicted_log_change"], candidates[1]["predicted_log_change"],
                      rel_tol=1e-9, abs_tol=1e-10):
        why = "indistinguishable_minimum"
    return {"patient": row["patient"], "status": "abstained" if why else "ranked", "reason": why,
            "top_regimen": None if why else candidates[0]["regimen"], "complete_support": complete,
            "candidates": candidates}


def apply_frozen(model, rows):
    """Rank the documented alternatives by lowest predicted burden at the frozen horizon."""
    rows = _patients(rows)
    _verify(model, rows)
    return {"schema": "frozen-rankings.v1", "model_sha256": model["model_sha256"],
            "horizon_days": model["horizon_days"], "predictions": [_predict(model, row) for row in rows]}


def _paired_comparison(gains):
    """Common patient resamples preserve the covariance among all comparator errors."""
    estimates = gains.mean(axis=0)
    draws = []
    if len(gains) >= 2:
        rng = np.random.default_rng(42)
        for _ in range(1000):
            sample = rng.integers(len(gains), size=len(gains))
            draws.append(gains[sample].mean(axis=0))
    def interval(samples):
        return np.quantile(samples, [0.025, 0.975]).tolist() if draws else None
    draws_array = np.array(draws) if draws else np.empty((0, len(COMPARATORS)))
    each = {name: {"mean_gain": float(estimates[j]), "bootstrap_95_percent": interval(draws_array[:, j])}
            for j, name in enumerate(COMPARATORS)}
    best = {"comparator": COMPARATORS[int(np.argmin(estimates))], "mean_gain": float(estimates.min()),
            "bootstrap_95_percent": interval(draws_array.min(axis=1))}
    return each, best


def evaluate_frozen(model, rows):
    """Compare frozen factual-arm predictions at the observed time with independently recorded volumes."""
    rows = _patients(rows)
    rankings = apply_frozen(model, rows)["predictions"]
    errors = []
    excluded = Counter()
    agreements = []
    arm_counts = Counter()
    for row, rank in zip(rows, rankings):
        if row.get("factual_exclusion"):
            excluded[row["factual_exclusion"]] += 1
            continue
        arm = row.get("regimen")
        candidates = {c["regimen"]: c for c in rank["candidates"]}
        if arm is not None and arm not in candidates:
            raise ValueError("Recorded validation regimen was absent from the predecision eligible set")
        if rank["top_regimen"] is not None and arm is not None:
            agreements.append(arm == rank["top_regimen"])
        if arm is None:
            excluded["missing_recorded_regimen"] += 1
            continue
        if (row.get("followup_burden") is None) != (row.get("followup_days") is None):
            raise ValueError("Follow-up volume and timing must be provided together")
        if row.get("followup_burden") is None:
            excluded["missing_measured_followup"] += 1
            continue
        observed, days = _observed(row)
        actual_arm = candidates[arm]
        if not actual_arm["supported"]:
            excluded[actual_arm["reason"]] += 1
            continue
        raw = _state(row, model["horizon_days"])
        state = (np.array(raw) - model["center"]) / model["scale"]
        predictions = [actual_arm["slope_per_horizon"], model["source_mean"], model["regimen_mean"][arm],
                       raw[1], raw[1] + _linear(model["pooled_growth"], state)]
        predicted_change = np.maximum(-raw[0], np.asarray(predictions) * (days / model["horizon_days"]))
        case_errors = np.abs(predicted_change - observed)
        if not np.all(np.isfinite(case_errors)):
            raise ValueError("Non-finite factual-arm evaluation error")
        errors.append(case_errors)
        arm_counts[arm] += 1
    names = (MODEL, *COMPARATORS)
    metrics, paired, best = {}, {}, None
    status = "no_evaluable_outcomes"
    if errors:
        values = np.asarray(errors)
        metrics = dict(zip(names, map(float, values.mean(axis=0))))
        paired, best = _paired_comparison(values[:, 1:] - values[:, :1])
        ci = best["bootstrap_95_percent"]
        status = "positive_on_supported_cases" if ci and ci[0] > 0 else "inconclusive"
    return {"schema": "external-outcomes.v1", "model_sha256": model["model_sha256"], "status": status,
            "patients": len(rows), "evaluable_patients": len(errors), "exclusions": dict(excluded),
            "evaluated_by_regimen": dict(sorted(arm_counts.items())),
            "endpoint": "mean_absolute_log1p_volume_error_at_observed_followup",
            "metrics": metrics, "paired_comparisons": paired, "best_comparator_gain": best,
            "ranking_agreement": {"patients": len(agreements),
                                  "fraction_matching_recorded_regimen": float(np.mean(agreements)) if agreements else None}}
