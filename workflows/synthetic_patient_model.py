"""Load and apply the synthetic patient model."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

FEATURES = ["log_baseline", "er", "pr", "her2", "grade", "A", "A_missing", "B", "B_missing", "M"]


def load_model(path):
    model = json.loads(Path(path).read_bytes())
    if model.get("clinical_release") is not False or model.get("status") != "synthetic_only_patient_model":
        raise ValueError("Not a synthetic research model")
    return model


def _row_features(row):
    features = {"log_baseline": math.log(float(row["baseline_ftv_cm3"])),
                "er": 1.0 if row["pathology"]["er"] == "Positive" else 0.0,
                "pr": 1.0 if row["pathology"]["pr"] == "Positive" else 0.0,
                "her2": 1.0 if row["pathology"]["her2"] == "Positive" else 0.0,
                "grade": float(row["pathology"]["grade"])}
    for key, field in (("A", "A_alphagenome_synthetic"), ("B", "B_boltz_synthetic")):
        value = row["molecular_features"][field]
        features[key] = value
        features[key + "_missing"] = 1.0 if value is None else 0.0
    features["M"] = float(row["molecular_features"]["M_cellgemma_reference"])
    return np.asarray([features[name] for name in FEATURES], dtype=float)


def predict(model, rows):
    matrix = np.stack([_row_features(row) for row in rows])
    medians = np.asarray(model["coefficients"]["medians"], dtype=float)
    mean = np.asarray(model["coefficients"]["mean"], dtype=float)
    sd = np.asarray(model["coefficients"]["sd"], dtype=float)
    weights = np.asarray(model["coefficients"]["weights"], dtype=float)
    matrix = np.where(np.isfinite(matrix), matrix, medians)
    z = (matrix - mean) / sd
    z = np.column_stack([np.ones(len(z)), z])
    ratio = np.exp(z @ weights)
    return np.array([row["baseline_ftv_cm3"] for row in rows]) * ratio
