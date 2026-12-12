"""Bridge protein structures to tumor volume and tissue effect evidence.

This is an evidence bridge, not a mechanistic volume predictor. It links a
patient target to a folded structure, a candidate and the measured/synthetic
tumor volume, and explicitly reports that the tissue effect is unmeasured
unless binding and pharmacodynamic evidence exist.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from onkorag.workflows.patient_target_selection import rank_targets
from onkorag.workflows.tissue_effect_bounds import bounds
from onkorag.workflows.cbioportal_target_prior import context as target_prior
from onkorag.workflows.spatial_reference import prior as spatial_prior
from onkorag.workflows.patient_spatial_prior import build as patient_spatial_prior
from onkorag.workflows.structure_tissue_coupling import build as coupling_prior

ROOT = Path(__file__).resolve().parents[3]
COHORT = ROOT / "experiments/synthetic-patient-cohort-1000/cohort.jsonl"
RNA = ROOT / "experiments/synthetic-patient-cohort-1000/rna.npz"
PANEL = ROOT / "data/targets/target_panel.json"
STRUCTURES = ROOT / "experiments/protein-structures/index.json"
PARENTS = ROOT / "data/targets/target_candidate_parents.json"


def build(patient_id):
    records = [json.loads(line) for line in COHORT.read_text().splitlines() if line]
    record = next((row for row in records if row["synthetic_person_id"] == patient_id), None)
    if record is None:
        return {"clinical_release": False, "status": "unknown_patient", "patient": patient_id,
                "abstain": True, "reason": "No linked synthetic RNA/volume record."}
    rna = np.load(RNA)
    expression = {gene: float(value) for gene, value in zip(rna["genes"], rna["expression"][record["rna_index"]])}
    targets = rank_targets(json.loads(PANEL.read_bytes())["targets"], expression)
    top = targets[0]
    structures = json.loads(STRUCTURES.read_bytes())["structures"]
    matches = [row for row in structures if row.get("gene") == top["gene"] and row.get("png")]
    structure = max(matches, key=lambda row: row.get("mean_plddt") or 0) if matches else None
    parents = json.loads(PARENTS.read_bytes())["targets"]
    parent = next((row for row in parents if row["patient_target"] == top["gene"]), None)
    baseline = float(record["baseline_ftv_cm3"])
    latest = float(record["visits"][-1]["ftv_cm3"])
    change = (latest - baseline) / baseline * 100 if baseline else None
    days = record.get("visits", [{}])[-1].get("day")
    growth = (record.get("kinetics") or {}).get("growth")
    effect_bounds = bounds(baseline, latest, days, growth)
    bulk_prior = target_prior(top["gene"], top["expression_z"])
    spatial = spatial_prior(top["gene"])
    patient_spatial = patient_spatial_prior(patient_id)
    coupling = coupling_prior(patient_id)
    spatial_status = coupling.get("status")
    blockers = []
    if structure is None:
        blockers.append("no folded structure for this target")
    if parent is None:
        blockers.append("no candidate parent drug for this target")
    blockers.extend(["binding is not measured", "target dependency is not measured",
                     "no measured spatial transcriptomics or pharmacodynamic imaging"])
    return {
        "clinical_release": False,
        "status": "evidence_bridge",
        "patient": patient_id,
        "target": {"gene": top["gene"], "class": top["target_class"],
                   "expression": top["expression"], "expression_z": top["expression_z"],
                   "evidence_status": top["evidence_status"]},
        "structure": None if structure is None else {
            "job_id": structure["job_id"], "gene": structure["gene"],
            "mean_plddt": structure["mean_plddt"], "length": structure["length"],
            "image": structure["png"], "cif": structure["cif"],
        },
        "candidate": None if parent is None else {
            "parent_drug": parent["parent_drug"], "patient_target": parent["patient_target"],
            "binding_status": "not_measured",
        },
        "tumor_volume": {"baseline_cm3": baseline, "latest_cm3": latest,
                         "observed_change_pct": change,
                         "source": "synthetic trajectory; not a structure-derived prediction"},
        "effect_bounds": effect_bounds,
        "bulk_prior": bulk_prior,
        "spatial_reference": spatial,
        "patient_spatial_prior": patient_spatial,
        "coupling": coupling,
        "tissue_effect": {
            "status": "unmeasured",
            "direction": "unknown",
            "reason": "Structure and expression localise the hypothesis; they do not measure tissue effect.",
            "spatial_mapping": ("model prior on template geometry (unvalidated); "
                                "measured spatial transcriptomics unavailable; "
                                "pharmacodynamic imaging unavailable"),
            "spatial_prior_status": spatial_status,
            "measured_spatial_transcriptomics": False,
            "pharmacodynamic_imaging": False,
        },
        "chain": [
            {"step": "target", "value": top["gene"], "status": "hypothesis"},
            {"step": "structure", "value": structure["job_id"] if structure else None,
             "status": "available" if structure else "missing"},
            {"step": "candidate", "value": parent["parent_drug"] if parent else None,
             "status": "hypothesis" if parent else "missing"},
            {"step": "binding", "value": None, "status": "not_measured"},
            {"step": "tissue", "value": "FTV", "status": "volume_context_only"},
            {"step": "effect", "value": None, "status": "unmeasured"},
        ],
        "blockers": blockers,
        "abstain": True,
    }
