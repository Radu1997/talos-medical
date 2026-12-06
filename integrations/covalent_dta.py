"""Ridge-regression covalent DTA baseline over declared features.

Requires measured labels. Toy labels are refused unless explicitly allowed, in
which case the model is marked illustrative and its metrics recover the toy
generator rather than biology.
"""
import math

import numpy as np

FEATURES = ("tier", "reactivity", "contacts", "variant_match", "recognition")


def _vector(record):
    values = []
    for name in FEATURES:
        value = record.get(name)
        if isinstance(value, bool):
            value = 1.0 if value else 0.0
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("feature " + name + " must be a finite number")
        values.append(float(value))
    return values


def fit(rows, alpha=1.0, allow_toy=False):
    """Fit ridge regression on rows: {status, features, target}."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("rows must be a non-empty list")
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not math.isfinite(alpha) or alpha < 0:
        raise ValueError("alpha must be finite and non-negative")
    statuses = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each row must be a dict")
        status = row.get("status")
        if status not in ("measured", "toy"):
            raise ValueError("row status must be measured or toy")
        statuses.add(status)
        target = row.get("target")
        if isinstance(target, bool) or not isinstance(target, (int, float)) or not math.isfinite(target):
            raise ValueError("target must be a finite number")
    if "toy" in statuses and not allow_toy:
        raise ValueError("measured labels are required; refuse toy labels without allow_toy")
    if "measured" in statuses and "toy" in statuses:
        raise ValueError("do not mix measured and toy labels")

    X = np.array([_vector(row.get("features") or {}) for row in rows], dtype=float)
    y = np.array([float(row["target"]) for row in rows], dtype=float)
    design = np.hstack([X, np.ones((len(X), 1))])
    penalty = np.eye(design.shape[1]) * float(alpha)
    penalty[-1, -1] = 0.0
    weights = np.linalg.solve(design.T @ design + penalty, design.T @ y)
    return {
        "weights": weights.tolist(),
        "features": list(FEATURES),
        "n": len(rows),
        "alpha": float(alpha),
        "label_status": sorted(statuses)[0],
        "scope": "measured_labels" if "measured" in statuses else "illustrative_toy",
    }


def predict(model, record):
    weights = np.array(model["weights"], dtype=float)
    vector = np.array(_vector(record), dtype=float)
    return float(vector @ weights[:-1] + weights[-1])


def _average_ranks(values):
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    index = 0
    while index < len(order):
        end = index
        while end + 1 < len(order) and values[order[end + 1]] == values[order[index]]:
            end += 1
        shared = (index + end) / 2.0 + 1.0
        for position in range(index, end + 1):
            ranks[order[position]] = shared
        index = end + 1
    return ranks


def _spearman(left, right):
    if len(left) < 3:
        return None
    lr, rr = _average_ranks(left), _average_ranks(right)
    ml, mr = sum(lr) / len(lr), sum(rr) / len(rr)
    numerator = sum((a - ml) * (b - mr) for a, b in zip(lr, rr))
    denominator = math.sqrt(sum((a - ml) ** 2 for a in lr) * sum((b - mr) ** 2 for b in rr))
    return numerator / denominator if denominator else None


def evaluate(model, rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("rows must be a non-empty list")
    predicted = []
    actual = []
    for row in rows:
        predicted.append(predict(model, row.get("features") or {}))
        actual.append(float(row["target"]))
    errors = [abs(p - a) for p, a in zip(predicted, actual)]
    return {
        "n": len(rows),
        "mae": sum(errors) / len(errors),
        "rmse": math.sqrt(sum((p - a) ** 2 for p, a in zip(predicted, actual)) / len(rows)),
        "spearman": _spearman(predicted, actual),
    }
