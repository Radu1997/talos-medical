"""Pure predictor for the learned DILI model (logistic regression on RDKit features)."""
from onkorag.core.numbers import finite_number as _number
import math


def predict(features, model, threshold=0.5):
    if not isinstance(features, dict):
        raise ValueError("features must be a dict")
    if not isinstance(model, dict):
        raise ValueError("model must be a dict")
    names = model.get("features")
    mean = model.get("mean")
    scale = model.get("scale")
    coef = model.get("coef")
    intercept = model.get("intercept")
    if not isinstance(names, list) or not names:
        raise ValueError("model.features must be a non-empty list")
    for key in ("mean", "scale", "coef"):
        if not isinstance(model.get(key), list) or len(model[key]) != len(names):
            raise ValueError("model." + key + " must match features")
    intercept = _number(intercept, "intercept")
    threshold = _number(threshold, "threshold")
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be in [0, 1]")
    score = intercept
    for index, name in enumerate(names):
        value = _number(features.get(name), "feature " + name)
        scale_value = _number(scale[index], "scale " + name)
        if scale_value == 0.0:
            raise ValueError("scale must be non-zero for " + name)
        score += _number(coef[index], "coef " + name) * (value - _number(mean[index], "mean " + name)) / scale_value
    probability = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, score))))
    return {
        "probability": probability,
        "band": "high" if probability >= threshold else "low",
        "threshold": threshold,
        "method": "learned_logistic_regression",
    }
