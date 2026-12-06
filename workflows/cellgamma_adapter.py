"""Deterministic single-sample CellGamma adapter for the trajectory experiment."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch

from onkorag.transfer.model import PhysicsCellModel


def drug_vector(regimen):
    if regimen == 1:
        return [0.0, 1.0, 0.0, 0.0, 0.0]
    if regimen == 2:
        return [1.0, 0.0, 0.0, 0.0, 0.0]
    if regimen == 3:
        return [1.0, 0.0, 0.0, 0.0, 1.0]
    return [0.0, 0.0, 0.0, 1.0, 0.0]


class CellGammaAdapter:
    def __init__(self, parameters_path, weights_path):
        parameters = json.loads(Path(parameters_path).read_text())
        checkpoint = torch.load(weights_path, map_location="cpu", weights_only=False)
        if checkpoint["genes"] != parameters["genes"]:
            raise ValueError("Adapter parameters and checkpoint gene order differ")
        self.genes = parameters["genes"]
        self.center = np.asarray(parameters["center"], dtype=np.float64)
        self.scale = np.asarray(parameters["scale"], dtype=np.float64)
        self.pca_mean = np.asarray(parameters["pca_mean"], dtype=np.float64)
        self.pca_components = np.asarray(parameters["pca_components"], dtype=np.float64)
        self.checkpoint_sha256 = parameters["checkpoint_sha256"]
        self.network = PhysicsCellModel(len(self.genes), drug_dim=5, hidden=64)
        self.network.load_state_dict(checkpoint["state_dict"])
        self.network.eval()

    def encode(self, profile, regimen):
        raw = np.array([float(profile.get(gene, 0.0)) for gene in self.genes])
        coverage = float(np.mean([gene in profile for gene in self.genes]))
        scaled = (raw - self.center) / self.scale
        expression_pc1 = float(np.dot(scaled - self.pca_mean, self.pca_components[0]))
        with torch.no_grad():
            delta = self.network(torch.tensor(scaled, dtype=torch.float32).reshape(1, -1),
                                 torch.tensor([drug_vector(regimen)], dtype=torch.float32))
        return {"expression_pc1": expression_pc1,
                "cellgamma_summary": float(delta["expression_delta"].mean().item()),
                "gene_coverage": coverage, "checkpoint_sha256": self.checkpoint_sha256,
                "evidence_class": "predicted"}
