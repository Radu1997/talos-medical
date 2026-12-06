"""Multi-task model: expression perturbation + numerical toxicity endpoint."""
from __future__ import annotations

import torch
from torch import nn


class PhysicsCellModel(nn.Module):
    def __init__(self, expression_dim, drug_dim=4, hidden=64):
        super().__init__()
        if expression_dim < 2:
            raise ValueError("expression_dim must be at least 2")
        self.encoder = nn.Sequential(
            nn.Linear(expression_dim + drug_dim, hidden), nn.ReLU(),
            nn.Linear(hidden, hidden), nn.ReLU(),
        )
        self.expression_head = nn.Linear(hidden, expression_dim)
        self.toxicity_head = nn.Linear(hidden, 1)

    def forward(self, expression, drug):
        if expression.dim() != 2 or drug.dim() != 2:
            raise ValueError("expression and drug must be 2-D tensors")
        if expression.shape[0] != drug.shape[0]:
            raise ValueError("expression and drug batch sizes differ")
        latent = self.encoder(torch.cat([expression, drug], dim=1))
        return {"expression_delta": self.expression_head(latent),
                "toxicity_logit": self.toxicity_head(latent).squeeze(-1),
                "latent": latent}
