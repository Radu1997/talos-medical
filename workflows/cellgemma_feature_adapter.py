"""Optional CellGemma baseline feature contract with clinical-only fallback."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime

import numpy as np

CELLGEMMA_MODEL_ID = "google/cellgemma-e4b"
CELLGEMMA_REVISION = "6212145e0131d3744171739ea5232afc6aaa7c76"
CELLGAMMA_MODEL_ID = "onkorag-cellgamma-source"
SUPPORTED_ASSAY = "tahoe-100m"
SUPPORTED_PREPROCESSING = "balanced-20cell-depth1543-log1p"
AXIS_GENES = 19720


def _date(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def feature_checksum(vector):
    return hashlib.sha256(np.asarray(vector, dtype="<f4").tobytes()).hexdigest()


def validate(record, *, cutoff=None, expected_checksum=None):
    """Return a feature decision; never raises for ordinary missing/incompatible evidence."""
    reasons = []
    if not record:
        return {"status": "missing", "reasons": ["molecular_record_absent"], "vector": None}
    if record.get("model_id") != CELLGEMMA_MODEL_ID:
        reasons.append("unsupported_model_id")
    if record.get("model_revision") != CELLGEMMA_REVISION:
        reasons.append("unsupported_model_revision")
    if record.get("assay") != SUPPORTED_ASSAY:
        reasons.append("unsupported_assay")
    if record.get("preprocessing") != SUPPORTED_PREPROCESSING:
        reasons.append("unsupported_preprocessing")
    for field in ("specimen_id", "collected_at", "result_available_at", "artifact_sha256"):
        if not record.get(field):
            reasons.append("missing_" + field)
    available = _date(record.get("result_available_at"))
    if cutoff is not None and available is not None and available > _date(cutoff):
        reasons.append("result_after_cutoff")
    vector = record.get("vector")
    if vector is None:
        reasons.append("vector_absent")
    else:
        vector = np.asarray(vector, dtype=np.float64)
        if vector.shape != (AXIS_GENES,):
            reasons.append("vector_wrong_axis")
        elif not np.isfinite(vector).all() or (vector < 0).any():
            reasons.append("vector_nonfinite_or_negative")
        elif expected_checksum and feature_checksum(vector) != expected_checksum:
            reasons.append("artifact_checksum_mismatch")
        elif record.get("artifact_sha256") != feature_checksum(vector):
            reasons.append("record_checksum_mismatch")
    if reasons:
        status = "missing" if not record else "unsupported_or_unavailable"
        return {"status": status, "reasons": reasons, "vector": None}
    return {"status": "ready", "reasons": [], "vector": vector}


def predict(clinical_predictor, record, *, cutoff, expected_checksum=None, **kwargs):
    """Run the molecular branch only when ready; otherwise return the clinical-only path."""
    decision = validate(record, cutoff=cutoff, expected_checksum=expected_checksum)
    if decision["status"] == "ready":
        return {
            "branch": "molecular",
            "molecular_status": "ready",
            "prediction": clinical_predictor(molecular=decision["vector"], **kwargs),
            "abstention_reasons": [],
        }
    return {
        "branch": "clinical_only",
        "molecular_status": decision["status"],
        "prediction": clinical_predictor(molecular=None, **kwargs),
        "abstention_reasons": decision["reasons"],
    }
