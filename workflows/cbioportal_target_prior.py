"""Bulk cBioPortal target-expression prior.

This derives a cohort-level prior: how often a target is overexpressed in
breast tumours. It does not derive a spatial map, drug distribution or
pharmacodynamic effect; cBioPortal does not contain those measurements.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PRIORS = ROOT / "experiments/cbioportal-target-priors/priors.json"


def context(gene, patient_z=None):
    data = json.loads(PRIORS.read_bytes())
    row = next((item for item in data["targets"] if item.get("gene") == gene), None)
    if row is None or "error" in row:
        return {"status": "unavailable", "gene": gene,
                "reason": "no cBioPortal bulk prior"}
    return {
        "status": "bulk_prior_only",
        "clinical_release": False,
        "gene": gene,
        "cohort": data["study"],
        "n": row["n"],
        "median_z": row["median_z"],
        "iqr_z": [row["q25_z"], row["q75_z"]],
        "fraction_overexpressed": row["fraction_over_2"],
        "fraction_underexpressed": row["fraction_under_minus_2"],
        "patient_expression_z": patient_z,
        "interpretation": (
            "Cohort-level bulk expression prior. It estimates how often this "
            "target is overexpressed across breast tumours, not which tumour "
            "regions express it."
        ),
        "spatial_effect": "unavailable",
    }
