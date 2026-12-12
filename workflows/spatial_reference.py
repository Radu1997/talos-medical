"""Lookup for the public breast spatial reference prior."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PRIORS = ROOT / "experiments/spatial-reference/priors.json"


def prior(gene):
    data = json.loads(PRIORS.read_bytes())
    row = next((item for item in data["targets"] if item.get("gene") == gene), None)
    if row is None:
        return {"status": "unavailable", "gene": gene}
    return {
        "status": "reference_prior_only",
        "gene": gene,
        "reference": data["reference"],
        "enrichment": row.get("enrichment"),
        "tumor_stroma_log2_ratio": row.get("tumor_stroma_log2_ratio"),
        "tumor_fraction_expressing": row.get("tumor_fraction_expressing"),
        "stroma_fraction_expressing": row.get("stroma_fraction_expressing"),
        "patient_specific": False,
        "note": data["note"],
    }
