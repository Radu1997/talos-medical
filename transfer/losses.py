"""Losses for the physics-informed cell-response model.

- cellgamma_loss: expression-perturbation loss (MSE + cosine), in the spirit of
  CellGemma's predicted expression change.
- numerical_loss: regression/classification loss for the toxicity or outcome
  endpoint.
- physics_loss: residual of a Hill exposure-response and a monotonicity penalty.
"""
from __future__ import annotations

import torch


def cellgamma_loss(predicted_delta, observed_delta, expression_weight=0.5):
    if predicted_delta.shape != observed_delta.shape:
        raise ValueError("predicted and observed expression deltas must match")
    mse = torch.mean((predicted_delta - observed_delta) ** 2)
    cosine = torch.nn.functional.cosine_similarity(predicted_delta, observed_delta, dim=-1)
    return expression_weight * mse + (1.0 - expression_weight) * (1.0 - cosine.mean())


def numerical_loss(predicted, observed, kind="mse"):
    if predicted.shape != observed.shape:
        raise ValueError("predicted and observed endpoint shapes must match")
    if kind == "mse":
        return torch.mean((predicted - observed) ** 2)
    if kind == "bce":
        return torch.nn.functional.binary_cross_entropy_with_logits(predicted, observed)
    raise ValueError("kind must be 'mse' or 'bce'")


def physics_loss(exposure, response, ec50=1.0, hill=1.0, emax=1.0):
    """Penalise deviation from a Hill curve and non-monotonic response."""
    exposure = exposure.reshape(-1)
    response = response.reshape(-1)
    if exposure.shape != response.shape:
        raise ValueError("exposure and response must match")
    exposure = torch.clamp(exposure, min=1e-6)
    predicted = emax * exposure ** hill / (ec50 ** hill + exposure ** hill)
    residual = torch.mean((response - predicted) ** 2)
    order = torch.argsort(exposure)
    sorted_response = response[order]
    monotonic = torch.relu(-(sorted_response[1:] - sorted_response[:-1]))
    return residual + torch.mean(monotonic)
