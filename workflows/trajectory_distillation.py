"""Fold-local privileged teacher and baseline-only neural trajectory student."""
import math

import numpy as np
from scipy.optimize import minimize
from sklearn.linear_model import Ridge

from onkorag.workflows import tumor_trajectories as trajectory


STUDENTS = ("neural_measured", "neural_kinetic", "neural_distilled")


def fit_response_head(rows, series, paired, kinetics):
    """Learn a time-dependent molecular correction against measured log burden."""
    linked = [(row, visits, paired[row["patient"]]) for row, visits in zip(rows, series)
              if row["patient"] in paired]
    head = {"status": "insufficient_linked_training", "paired_patients": len(linked)}
    if len(linked) < 5:
        return head
    signals = np.asarray([pair["features"] for _, _, pair in linked])
    center, scale = signals.mean(axis=0), signals.std(axis=0)
    if not np.any(scale > 1e-8):
        return {**head, "status": "constant_molecular_signals"}
    scale[scale < 1e-8] = 1
    x, y, weights = [], [], []
    for (_, visits, _), signal in zip(linked, (signals - center) / scale):
        base = visits[0][1]
        for time, measured in visits[1:]:
            t = time / kinetics["horizon"]
            x.append(np.r_[t * signal, t * t * signal])
            y.append(math.log1p(measured) - math.log1p(trajectory.kinetic_size(time, base, **kinetics)))
            weights.append(1 / (len(visits) - 1))
    model = Ridge(alpha=1.0, fit_intercept=False).fit(x, y, sample_weight=weights)
    return {**head, "status": "fitted", "center": center.tolist(), "scale": scale.tolist(),
            "coef": model.coef_.tolist(), "training_pairs": [p["receipt_key"] for _, _, p in linked]}


def teacher_log_burden(time, kinetic, horizon, head, pair):
    predicted = math.log1p(kinetic)
    if head["status"] == "fitted" and pair is not None:
        z = (np.asarray(pair["features"]) - head["center"]) / head["scale"]
        t = time / horizon
        predicted += float(np.r_[t * z, t * t * z] @ head["coef"])
    return max(0., predicted)


def _unpack(params):
    hidden = params[:12].reshape(6, 2)
    return hidden, params[12:18], params[18:24], params[24]


def fit_student(x, targets, weights, seed):
    """Fit six tanh units. Multiplication by elapsed time enforces the measured baseline."""
    x, targets, weights = map(np.asarray, (x, targets, weights))
    weights = weights / weights.sum()
    initial = np.random.default_rng(seed).normal(0, 0.25, 25)
    def objective(params):
        hidden, bias, output, intercept = _unpack(params)
        activation = np.tanh(x @ hidden.T + bias)
        time = x[:, 0]
        error = time * (activation @ output + intercept) - targets
        weighted = 2 * weights * error * time
        delta = weighted[:, None] * output * (1 - activation**2)
        grad = np.r_[(delta.T @ x).ravel(), delta.sum(axis=0), weighted @ activation, weighted.sum()]
        return float(weights @ (error**2) + 0.001 * (params @ params)), grad + 0.002 * params
    result = minimize(objective, initial, jac=True, method="L-BFGS-B", options={"maxiter": 1000})
    if not result.success or not np.isfinite(result.x).all():
        raise ValueError(f"Neural trajectory fit failed: {result.message}")
    return result.x.tolist()


def student_burden(params, time, base, center, horizon):
    t = time / horizon
    x = np.array([t, math.log1p(base) - center])
    hidden, bias, output, intercept = _unpack(np.asarray(params))
    delta = t * (np.tanh(hidden @ x + bias) @ output + intercept)
    return math.expm1(max(0., math.log1p(base) + delta))


def forecast(release, arm, base, times):
    if release["schema"] != "trajectory-student.v1" or release["clinical_release"] is not False:
        raise ValueError("Unexpected student artifact")
    if not math.isfinite(base) or base <= 0 or any(not math.isfinite(t) or t < 0 for t in times):
        raise ValueError("Expected finite positive baseline and nonnegative times")
    model = release["arms"].get(arm)
    if model is None or not model["baseline_range"][0] <= base <= model["baseline_range"][1]:
        return {"clinical_release": False, "status": "unsupported_arm_or_baseline", "trajectory": []}
    points = []
    for t in times:
        if t > model["last_time"]:
            points.append({"time": t, "status": "outside_training_horizon"})
            continue
        burden = student_burden(model["weights"], t, base, model["center"], model["horizon"])
        points.append({"time": t, "burden": burden, "fractional_change": (burden - base) / base})
    return {"clinical_release": False, "status": "modeled", "training_teacher": model["teacher"],
            "unit": release["unit"], "clock": release["clock"], "trajectory": points}


def distill(rows, series, paired, model, virtual, spec):
    kinetics = model["kinetics"]
    horizon = kinetics["horizon"]
    head = fit_response_head(rows, series, paired, kinetics)
    real_x, mid_x, real_y, kinetic_y, molecular_y, weights = [], [], [], [], [], []
    for row, visits in zip(rows, series):
        base = visits[0][1]
        for time, observed in visits[1:]:
            real_x.append([time / horizon, math.log1p(base) - model["center"]])
            real_y.append(math.log1p(observed) - math.log1p(base))
            weights.append(1 / (len(visits) - 1))
    baselines = {r["patient"]: v[0][1] for r, v in zip(rows, series)}
    for point in virtual:
        key, time = point["training_parent"], point["time"]
        base, pair = baselines[key], paired.get(key)
        modeled = teacher_log_burden(time, point["kinetic"], horizon, head, pair)
        used = head["status"] == "fitted" and pair is not None
        point.update(teacher_burden=math.expm1(modeled), teacher_source="boltz_cellgemma" if used else "kinetic",
                     pair_receipt=pair["receipt_key"] if used else None)
        mid_x.append([time / horizon, math.log1p(base) - model["center"]])
        kinetic_y.append(math.log1p(point["kinetic"]) - math.log1p(base))
        molecular_y.append(modeled - math.log1p(base))
    weights = np.asarray(weights)
    mix = spec["virtual_loss_fraction"]
    combined = np.r_[(1 - mix) * weights, mix * weights]
    measured = fit_student(real_x, real_y, weights, spec["seed"])
    kinetic = fit_student(real_x + mid_x, real_y + kinetic_y, combined, spec["seed"])
    distilled = (fit_student(real_x + mid_x, real_y + molecular_y, combined, spec["seed"])
                 if head["status"] == "fitted" else kinetic)
    model.update(molecular_teacher=head, students=dict(zip(STUDENTS, (measured, kinetic, distilled))))
