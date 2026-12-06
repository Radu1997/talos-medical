"""Training and transfer loops for the physics-informed cell model."""
from __future__ import annotations

import torch

from .losses import cellgamma_loss, numerical_loss, physics_loss


def _batch(expression, drug, observed_delta, toxicity, exposure):
    return (torch.as_tensor(expression, dtype=torch.float32),
            torch.as_tensor(drug, dtype=torch.float32),
            torch.as_tensor(observed_delta, dtype=torch.float32),
            torch.as_tensor(toxicity, dtype=torch.float32),
            torch.as_tensor(exposure, dtype=torch.float32))


def fit(model, expression, drug, observed_delta, toxicity, exposure,
        epochs=50, lr=1e-3, expression_weight=1.0, toxicity_weight=1.0,
        physics_weight=0.1, toxicity_kind="mse"):
    tensors = _batch(expression, drug, observed_delta, toxicity, exposure)
    expression_t, drug_t, delta_t, toxicity_t, exposure_t = tensors
    optimizer = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
    history = []
    for _ in range(epochs):
        model.train()
        optimizer.zero_grad()
        output = model(expression_t, drug_t)
        loss = (expression_weight * cellgamma_loss(output["expression_delta"], delta_t)
                + toxicity_weight * numerical_loss(output["toxicity_logit"], toxicity_t, kind=toxicity_kind)
                + physics_weight * physics_loss(exposure_t, output["toxicity_logit"]))
        loss.backward()
        optimizer.step()
        history.append(float(loss.item()))
    return {"loss_history": history, "final_loss": history[-1] if history else None}


def transfer(model, expression, drug, observed_delta, toxicity, exposure,
             freeze_encoder=True, epochs=30, lr=5e-4, **kwargs):
    if freeze_encoder:
        for parameter in model.encoder.parameters():
            parameter.requires_grad = False
    return fit(model, expression, drug, observed_delta, toxicity, exposure,
               epochs=epochs, lr=lr, **kwargs)
