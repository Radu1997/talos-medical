"""Structure-to-tissue coupling prior.

Coupling = p(target expression) x reference tumour enrichment x structural
confidence. It is a model score for mapping, not a measured tissue effect.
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
STRUCTURES = ROOT / "experiments/protein-structures/index.json"
REFERENCE = ROOT / "experiments/spatial-reference/priors.json"


def build(patient_id):
    records = [json.loads(line) for line in (COHORT / "cohort.jsonl").read_text().splitlines() if line]
    record = next((row for row in records if row["synthetic_person_id"] == patient_id), None)
    if record is None:
        return {"status": "unknown_patient", "patient": patient_id}
    rna = np.load(COHORT / "rna.npz")
    matrix = rna["expression"]
    index = {gene: i for i, gene in enumerate(rna["genes"])}
    panel = json.loads(PANEL.read_bytes())["targets"]
    expression = {row["gene"]: float(matrix[record["rna_index"], index[row["gene"]]])
                  for row in panel if row["gene"] in index}
    top = rank_targets(panel, expression)[0]
    reference = next((row for row in json.loads(REFERENCE.read_bytes())["targets"]
                      if row.get("gene") == top["gene"]), None)
    low_reference = reference is None or reference.get("enrichment") == "insufficient"
    structures = [row for row in json.loads(STRUCTURES.read_bytes())["structures"]
                  if row.get("gene") == top["gene"] and row.get("png")]
    structure = max(structures, key=lambda row: row.get("mean_plddt") or 0) if structures else None
    p_expression = 1.0 / (1.0 + math.exp(-float(top["expression_z"])))
    ratio = (reference or {}).get("tumor_stroma_log2_ratio")
    reference_factor = 0.25 if low_reference else 1.0 / (1.0 + math.exp(-float(ratio or 0.0)))
    structure_factor = (max(0.2, float(structure["mean_plddt"]) / 100.0) if structure else 0.3)
    coupling = p_expression * reference_factor * structure_factor
    return {
        "clinical_release": False,
        "status": "coupling_prior_low_reference" if low_reference else "coupling_prior",
        "patient": patient_id,
        "target": {"gene": top["gene"], "expression_z": top["expression_z"],
                   "p_expression": p_expression},
        "structure": None if structure is None else {
            "job_id": structure["job_id"], "mean_plddt": structure["mean_plddt"],
            "factor": structure_factor,
        },
        "reference": {"enrichment": (reference or {}).get("enrichment", "insufficient"),
                      "log2_ratio": ratio, "factor": reference_factor},
        "coupling": {"score": coupling, "label": "structure-tissue coupling prior",
                     "measured_effect": False, "validation": "none",
                     "geometry": "template ISPY1_1002"},
        "effect": {"status": "unmeasured", "direction": "unknown",
                   "spatial_transcriptomics": "model prior only",
                   "pharmacodynamic_imaging": "unavailable"},
    }
