"""Assay-trained bounded regression. Boltz affinity is a feature, never a viability label."""
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge

from onkorag.integrations.contracts import digest


def vector(values):
    result = np.asarray(values, dtype=float)
    if result.ndim != 1 or not result.size or not np.isfinite(result).all():
        raise ValueError("Features must be a finite nonempty vector")
    return result


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -40, 40)))


def fit_viability(data):
    """Explicit donor- AND molecule-disjoint validation; calibration is a later step."""
    if data["schema_version"] != "viability-training/v1":
        raise ValueError("Invalid viability training schema")
    spec = data["feature_spec"]
    required = {"version", "omics_model", "omics_revision", "embedding_dimensions", "boltz_revision",
                "target_sequence_sha256", "assay_protocol_id", "preprocessing_id"}
    if set(spec) != required or spec["version"] != "omics-descriptors-boltz-exposure/v1":
        raise ValueError("Supply the exact native feature specification")
    if type(spec["embedding_dimensions"]) is not int or spec["embedding_dimensions"] < 1:
        raise ValueError("Invalid embedding dimensions")
    rows = data["records"]
    if any(r["split"] not in {"train", "validation"} for r in rows):
        raise ValueError("Do not fit on conformal calibration or test data")
    train = [r for r in rows if r["split"] == "train"]
    valid = [r for r in rows if r["split"] == "validation"]
    for partition in (train, valid):
        if len({r["donor_id"] for r in partition}) < 2 or len({r["molecule_id"] for r in partition}) < 2:
            raise ValueError("Each partition requires at least two donors and molecules")
    for key in ("donor_id", "molecule_id"):
        if {r[key] for r in train} & {r[key] for r in valid}:
            raise ValueError("Training and validation donors/molecules must be disjoint")
    for r in rows:
        if (r["reference_kind"] != "experimental_assay" or not r["review_id"]
                or type(r["viability_fraction"]) not in (int, float)
                or not 0 <= r["viability_fraction"] <= 1
                or len(vector(r["features"])) != spec["embedding_dimensions"] + 10):
            raise ValueError("Independent assay labels and matching feature vectors required")
    x = np.stack([vector(r["features"]) for r in train])
    y = np.array([r["viability_fraction"] for r in train])
    mean, scale = x.mean(0), x.std(0)
    scale[scale < 1e-8] = 1
    # Fixed regularization, not selected by peeking at validation/calibration labels.
    model = Ridge(alpha=1.).fit((x - mean) / scale, np.log(np.clip(y, 1e-4, 1-1e-4) / (1-np.clip(y, 1e-4, 1-1e-4))))
    vx = np.stack([vector(r["features"]) for r in valid])
    vy = np.array([r["viability_fraction"] for r in valid])
    pred = sigmoid(model.predict((vx-mean)/scale))
    lower, upper = x.min(0), x.max(0)
    in_domain = ((vx >= lower) & (vx <= upper)).all(1)
    return {"schema_version": "viability-model/v1", "feature_spec": spec,
        "training_data_hash": digest(data), "training_donor_ids": sorted({r["donor_id"] for r in train}),
        "validation_donor_ids": sorted({r["donor_id"] for r in valid}),
        "training_molecule_ids": sorted({r["molecule_id"] for r in train}),
        "mean": mean.tolist(), "scale": scale.tolist(), "coef": model.coef_.tolist(),
        "intercept": float(model.intercept_), "lower": lower.tolist(), "upper": upper.tolist(),
        "validation": {"n": len(valid), "mae": float(np.mean(abs(pred-vy))),
                       "in_domain_fraction": float(in_domain.mean())},
        "clinical_validated": False, "model_kind": "logit_ridge_research_baseline"}


class ViabilityModel:
    def __init__(self, path, feature_spec):
        self.data = json.loads(Path(path).read_text(encoding="utf-8"))
        d = self.data
        if d["schema_version"] != "viability-model/v1" or d["feature_spec"] != feature_spec:
            raise ValueError("Viability model feature/protocol mismatch")
        n = feature_spec["embedding_dimensions"] + 10
        for k in ("mean", "scale", "coef", "lower", "upper"):
            if len(vector(d[k])) != n:
                raise ValueError("Invalid viability model dimensions")
        if (np.any(np.array(d["scale"]) <= 0) or not np.isfinite(d["intercept"])
                or np.any(np.array(d["lower"]) > d["upper"])):
            raise ValueError("Invalid viability model parameters")
        self.donors = set(d["training_donor_ids"]) | set(d["validation_donor_ids"])

    def predict(self, features, donor):
        if donor in self.donors:
            raise ValueError("Inference donor overlaps viability fitting/validation")
        x, d = vector(features), self.data
        if len(x) != len(d["coef"]):
            raise ValueError("Invalid inference dimensions")
        if np.any(x < np.array(d["lower"]) - 1e-8) or np.any(x > np.array(d["upper"]) + 1e-8):
            return None  # conservative support check, NOT an OOD guarantee
        return float(sigmoid(((x-d["mean"])/d["scale"]) @ d["coef"] + d["intercept"]))
