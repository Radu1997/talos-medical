"""Multi-task surrogate over physics labels with MC-dropout uncertainty.

The surrogate predicts affinity, barrier and efficiency from a feature vector.
It is a small MLP, not a graph network, but the interface is the one a GNN would
expose: fit on rows, predict mean and uncertainty per task.
"""
import math

import torch
from torch import nn

TASKS = ("affinity", "barrier", "efficiency")


class MultiTaskSurrogate(nn.Module):
    def __init__(self, input_dim, hidden=32, dropout=0.1):
        super().__init__()
        self.trunk = nn.Sequential(
            nn.Linear(input_dim, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, hidden), nn.ReLU(),
        )
        self.heads = nn.ModuleDict({name: nn.Linear(hidden, 1) for name in TASKS})

    def forward(self, features):
        hidden = self.trunk(features)
        return {name: head(hidden).squeeze(-1) for name, head in self.heads.items()}


def _tensor(rows):
    features = []
    targets = {name: [] for name in TASKS}
    for row in rows:
        vector = row.get("features")
        if not isinstance(vector, list) or not vector:
            raise ValueError("each row needs a non-empty features list")
        values = []
        for value in vector:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("features must be finite numbers")
            values.append(float(value))
        features.append(values)
        for name in TASKS:
            target = (row.get("targets") or {}).get(name)
            if isinstance(target, bool) or not isinstance(target, (int, float)) or not math.isfinite(target):
                raise ValueError("targets must provide finite " + name)
            targets[name].append(float(target))
    return torch.tensor(features, dtype=torch.float32), {
        name: torch.tensor(values, dtype=torch.float32) for name, values in targets.items()
    }


def fit_surrogate(rows, hidden=32, epochs=300, lr=1e-2, seed=0):
    if not isinstance(rows, list) or not rows:
        raise ValueError("rows must be a non-empty list")
    features, targets = _tensor(rows)
    torch.manual_seed(seed)
    model = MultiTaskSurrogate(features.shape[1], hidden=hidden)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_history = []
    for _ in range(epochs):
        model.train()
        optimizer.zero_grad()
        predictions = model(features)
        loss = sum(torch.mean((predictions[name] - targets[name]) ** 2) for name in TASKS)
        loss.backward()
        optimizer.step()
        loss_history.append(float(loss.item()))
    return {"model": model, "loss_history": loss_history, "input_dim": int(features.shape[1])}


def predict(model, features, samples=20):
    vector = [float(value) for value in features]
    tensor = torch.tensor([vector], dtype=torch.float32)
    model.train()  # keep dropout active for MC sampling
    with torch.no_grad():
        draws = [model(tensor) for _ in range(samples)]
    output = {}
    for name in TASKS:
        values = torch.stack([draw[name][0] for draw in draws])
        output[name] = {"mean": float(values.mean()), "sd": float(values.std(unbiased=False))}
    return output
