"""Independent NumPy implementation of the released Tahoe expression decoder."""
from pathlib import Path
import json

import numpy as np
from safetensors.numpy import load_file


def decode(text, genes, baseline, directory):
    config = json.loads((Path(directory) / "config.json").read_text())
    if config["input_dim"] != 12:
        raise ValueError("Unsupported decoder feature schema")
    state = load_file(str(Path(directory) / "model.safetensors"))
    widths = [13, *config["hidden_dims"], 1]
    axis = {gene: index for index, gene in enumerate(genes)}
    tokens = text.split()
    up = [axis[token[1:].upper()] for token in tokens if token.startswith("+") and token[1:].upper() in axis]
    down = [axis[token[1:].upper()] for token in tokens if token.startswith("-") and token[1:].upper() in axis]
    indices = up + down
    if not indices:
        raise ValueError("No recognized signed gene")
    features = np.array([[up_flag, rank, len(up), len(down), *([0] * 7), 1]
                         for up_flag, group in ((1, up), (0, down)) for rank in range(len(group))],
                        dtype=np.float32)
    control = baseline[indices].astype(np.float32).reshape(-1, 1)
    x = np.concatenate([features, control], axis=1)
    x = ((x - state["mlp.0.running_mean"]) / np.sqrt(state["mlp.0.running_var"] + 1e-5)
         * state["mlp.0.weight"] + state["mlp.0.bias"])
    for index in range(1, len(widths) - 1):
        x = x @ state[f"mlp.{2 * index - 1}.weight"].T + state[f"mlp.{2 * index - 1}.bias"]
        x = np.maximum(x, 0)
    activation = (x @ state[f"mlp.{2 * len(widths) - 3}.weight"].T
                  + state[f"mlp.{2 * len(widths) - 3}.bias"]).reshape(-1)
    eps = 1e-6
    scale = np.where(activation >= 0, control.reshape(-1) - eps, control.reshape(-1) + eps)
    curved = scale * np.expm1(np.clip(activation / scale, None, config.get("max_exp_arg", 88.0)))
    deltas = np.where(activation > 0, activation, curved) + eps
    result = baseline.copy()
    result[indices] = baseline[indices] + deltas
    return result, len(indices)
