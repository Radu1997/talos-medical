"""Guardrails for synthetic-only patient inference."""
from __future__ import annotations

import math

from onkorag.workflows.synthetic_patient_model import predict


def validate_input(record):
    if not isinstance(record, dict):
        raise ValueError("patient record must be a dict")
    if record.get("clinical_release") is not False:
        raise ValueError("clinical-release input rejected")
    if record.get("synthetic_person") is not True:
        raise ValueError("real or unlabeled patient input rejected")
    patient_id = record.get("synthetic_person_id")
    if not isinstance(patient_id, str) or not patient_id.startswith("SYN-"):
        raise ValueError("non-synthetic cohort id rejected")
    if record.get("same_patient") is not False:
        raise ValueError("same-patient link is not permitted")
    baseline = record.get("baseline_ftv_cm3")
    if isinstance(baseline, bool) or not isinstance(baseline, (int, float)) or baseline <= 0:
        raise ValueError("positive baseline_ftv_cm3 required")
    pathology = record.get("pathology")
    if not isinstance(pathology, dict):
        raise ValueError("pathology required")
    for key in ("er", "pr", "her2", "grade"):
        if key not in pathology:
            raise ValueError("missing pathology field: " + key)
    features = record.get("molecular_features")
    if not isinstance(features, dict):
        raise ValueError("molecular_features required")
    m_value = features.get("M_cellgemma_reference")
    if isinstance(m_value, bool) or not isinstance(m_value, (int, float)) or not math.isfinite(m_value):
        raise ValueError("finite M_cellgemma_reference required")
    return record


def predict_guarded(model, record, clinical_release=False):
    if clinical_release:
        raise ValueError("clinical-release inference rejected")
    validate_input(record)
    return float(predict(model, [record])[0])
