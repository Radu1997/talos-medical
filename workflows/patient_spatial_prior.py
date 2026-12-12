"""Patient-specific spatial target-expression prior.

The patient contributes bulk RNA and the top target. The spatial geometry is a
template MRI from the public I-SPY1 case; the compartment pattern comes from
the public breast Visium reference. This is a model prior, not measured spatial
transcriptomics and not a drug-distribution image.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from onkorag.workflows.patient_target_selection import rank_targets

ROOT = Path(__file__).resolve().parents[3]
COHORT = ROOT / "experiments/synthetic-patient-cohort-1000"
PANEL = ROOT / "data/targets/target_panel.json"
REFERENCE = ROOT / "experiments/spatial-reference/priors.json"


def build(patient_id):
    records = [json.loads(line) for line in (COHORT / "cohort.jsonl").read_text().splitlines() if line]
    record = next((row for row in records if row["synthetic_person_id"] == patient_id), None)
    if record is None:
        return {"status": "unknown_patient", "patient": patient_id}
    rna = np.load(COHORT / "rna.npz")
    expression_matrix = rna["expression"]
    gene_index = {gene: index for index, gene in enumerate(rna["genes"])}
    panel = json.loads(PANEL.read_bytes())["targets"]
    expression = {row["gene"]: float(expression_matrix[record["rna_index"], gene_index[row["gene"]]])
                  for row in panel if row["gene"] in gene_index}
    top = rank_targets(panel, expression)[0]
    reference = next((row for row in json.loads(REFERENCE.read_bytes())["targets"]
                      if row.get("gene") == top["gene"]), None)
    if reference is None or reference.get("enrichment") == "insufficient":
        return {"status": "insufficient_reference", "patient": patient_id, "target": top["gene"]}
    p_expression = 1.0 / (1.0 + math.exp(-float(top["expression_z"])))
    tumor_probability = p_expression * float(reference["tumor_fraction_expressing"])
    stroma_probability = p_expression * float(reference["stroma_fraction_expressing"])
    return {
        "clinical_release": False,
        "status": "patient_spatial_prior",
        "patient": patient_id,
        "target": {"gene": top["gene"], "expression_z": top["expression_z"],
                   "p_expression": p_expression},
        "reference": {"dataset": "Visium_Human_Breast_Cancer",
                      "enrichment": reference["enrichment"],
                      "tumor_stroma_log2_ratio": reference.get("tumor_stroma_log2_ratio")},
        "map": {"tumor_probability": tumor_probability,
                "stroma_probability": stroma_probability,
                "geometry": "template ISPY1_1002",
                "patient_specific": "target_and_expression_only"},
        "validation": "none",
        "note": ("Patient-specific target/expression prior on a template tumour "
                 "geometry. Not measured spatial transcriptomics."),
    }
