"""End-to-end research pipeline: MRI + spatial transcriptomics to therapy hypotheses.

Inputs:
  - MRI NIfTI and a tumour mask (same geometry);
  - a spatial transcriptomics NPZ with counts, genes, and dominant compartments;
  - optional clinical labs for the toxicity risk model.

The output is a research hypothesis with explicit abstention. It never emits a
clinical therapy recommendation without measured binding and toxicity data.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import nibabel as nib
import numpy as np

from onkorag.workflows.candidate_cellgemma_bridge import integrate
from onkorag.workflows.drug_candidate_generator import generate
from onkorag.workflows.patient_target_selection import rank_targets
from onkorag.workflows.toxicology_model import assess as assess_toxicity

ROOT = Path(__file__).resolve().parents[3]
PANEL = ROOT / "data/targets/target_panel.json"
STRUCTURES = ROOT / "experiments/protein-structures/index.json"
REFERENCE = ROOT / "experiments/spatial-reference/priors.json"
PARENTS = ROOT / "data/targets/target_candidate_parents.json"
CELLGEMMA_REFERENCE = ROOT / "experiments/composite-molecular-trajectories/e4b-hs578t-matched-1024-receipt.json"
RECEIPT_DIRS = (ROOT / "experiments/cellgemma-target-analogs",
                ROOT / "experiments/cellgemma-target-receipts",
                ROOT / "experiments/cellgemma-candidate-receipts")


def _structure_table():
    rows = json.loads(STRUCTURES.read_bytes())["structures"]
    best = {}
    for row in rows:
        if not row.get("png"):
            continue
        if row["gene"] not in best or (row.get("mean_plddt") or 0) > (best[row["gene"]].get("mean_plddt") or 0):
            best[row["gene"]] = row
    return best


def _spatial_evidence(spatial_path):
    data = np.load(spatial_path, allow_pickle=True)
    genes = [str(g) for g in data["genes"]]
    counts = data["counts"].astype(float)
    compartments = np.asarray(data["dominant_compartment"]).astype(str)
    totals = counts.sum(axis=1, keepdims=True)
    totals[totals == 0] = 1
    normalized = np.log1p(counts / totals * 1e6)
    tumour = compartments == "tumour"
    normal = compartments == "normal"
    panel = json.loads(PANEL.read_bytes())["targets"]
    available = [row for row in panel if row["gene"] in genes]
    tumour_mean = []
    normal_mean = []
    for row in available:
        index = genes.index(row["gene"])
        tumour_mean.append(float(normalized[tumour, index].mean()))
        normal_mean.append(float(normalized[normal, index].mean()))
    contrast = [a - b for a, b in zip(tumour_mean, normal_mean)]
    def z(values):
        values = np.asarray(values, dtype=float)
        sd = values.std()
        return (values - values.mean()) / sd if sd > 0 else np.zeros_like(values)
    zt, zc = z(tumour_mean), z(contrast)
    structures = _structure_table()
    references = {row["gene"]: row for row in json.loads(REFERENCE.read_bytes())["targets"]}
    rows = []
    for i, row in enumerate(available):
        gene = row["gene"]
        structure = structures.get(gene)
        reference = references.get(gene, {})
        structure_factor = max(0.2, (structure.get("mean_plddt") or 0) / 100.0) if structure else 0.3
        ratio = reference.get("tumor_stroma_log2_ratio")
        reference_factor = 0.25 if reference.get("enrichment") == "insufficient" else 1.0 / (1.0 + math.exp(-float(ratio or 0.0)))
        score = 0.4 * float(zt[i]) + 0.4 * float(zc[i]) + 0.1 * structure_factor + 0.1 * reference_factor
        rows.append({
            "gene": gene, "target_class": row["class"], "rationale": row["rationale"],
            "tumour_mean_log1p_cpm": tumour_mean[i], "normal_mean_log1p_cpm": normal_mean[i],
            "tumour_normal_contrast": contrast[i], "tumour_z": float(zt[i]), "contrast_z": float(zc[i]),
            "structure": None if structure is None else {
                "job_id": structure["job_id"], "mean_plddt": structure["mean_plddt"]},
            "structure_factor": structure_factor,
            "reference_enrichment": reference.get("enrichment", "insufficient"),
            "reference_factor": reference_factor,
            "score": score,
            "status": "hypothesis_only",
        })
    rows.sort(key=lambda item: (-item["score"], item["gene"]))
    return {"genes": genes, "tumour_spots": int(tumour.sum()), "normal_spots": int(normal.sum()),
            "targets": rows}


def _receipt(candidate_id):
    for directory in RECEIPT_DIRS:
        path = directory / (candidate_id + ".json")
        if path.is_file():
            try:
                return json.loads(path.read_text())
            except Exception:
                return None
    return None


def _candidate_rows(target):
    parents = json.loads(PARENTS.read_bytes())["targets"]
    parent = next((row for row in parents if row["patient_target"] == target), None)
    if parent is None:
        return [], None
    candidates = [{"candidate_id": parent["parent_drug"] + "-parent", "parent_drug": parent["parent_drug"],
                   "operation": "parent", "smiles": parent["parent_smiles"],
                   "molecular_weight": None, "qed": None, "toxicity_risk": "unknown"}]
    for row in generate(parent["parent_smiles"], limit=8):
        candidates.append({"candidate_id": row["candidate_id"], "parent_drug": parent["parent_drug"],
                           "operation": row["operation"], "smiles": row["smiles"],
                           "molecular_weight": row.get("properties", {}).get("molecular_weight"),
                           "qed": row.get("properties", {}).get("qed"),
                           "toxicity_risk": row.get("toxicity_risk", "unknown")})
    reference = json.loads(CELLGEMMA_REFERENCE.read_bytes()) if CELLGEMMA_REFERENCE.exists() else None
    for row in candidates:
        receipt = _receipt(row["candidate_id"])
        bridge = integrate(row, None, reference_receipt=reference, candidate_receipt=receipt)
        row.update({"cellgemma_status": bridge["cellgemma_status"],
                    "cellgemma_similarity": bridge["cellgemma_similarity"],
                    "stop_reason": (receipt or {}).get("stop_reason"),
                    "signed_tokens": (receipt or {}).get("recognized_signed_tokens"),
                    "binding_status": "not_measured"})
    candidates.sort(key=lambda row: (-(row["cellgemma_similarity"] or 0), row["candidate_id"]))
    return candidates, parent


def _labs_from_fhir(path):
    """Extract the non-oncological labs used by the pipeline from a FHIR bundle."""
    if isinstance(path, dict):
        bundle = path
    elif isinstance(path, str) and path.lstrip().startswith("{"):
        bundle = json.loads(path)
    else:
        bundle = json.loads(Path(path).read_text())
    mapping = {"2160-0": "creatinine_mg_dl", "1742-6": "alt_u_l", "1920-5": "ast_u_l",
               "1975-2": "bilirubin_mg_dl"}
    labs = {}
    for entry in bundle.get("entry", []):
        resource = entry.get("resource", {})
        if resource.get("resourceType") != "Observation":
            continue
        code = ((resource.get("code") or {}).get("coding") or [{}])[0].get("code")
        value = (resource.get("valueQuantity") or {}).get("value")
        if code in mapping and isinstance(value, (int, float)):
            labs[mapping[code]] = float(value)
    return labs


def run(mri_path, mask_path, spatial_path, labs=None, patient_id=None, labs_source=None, target_override=None):
    mri = nib.load(str(mri_path))
    mask = nib.load(str(mask_path))
    mask_data = mask.get_fdata() > 0.5
    zooms = np.abs(np.asarray(mask.header.get_zooms()[:3], dtype=float))
    tumour_volume = float(mask_data.sum() * np.prod(zooms))
    spatial = _spatial_evidence(spatial_path)
    if not spatial["targets"]:
        raise ValueError("No target-panel genes found in spatial transcriptomics")
    if target_override:
        matches = [row for row in spatial["targets"] if row["gene"] == target_override]
        if not matches:
            raise ValueError("target_override is not in the spatial target panel: " + str(target_override))
        top = matches[0]
    else:
        top = spatial["targets"][0]
    candidates, parent = _candidate_rows(top["gene"])
    toxicity = assess_toxicity(labs) if labs else {
        "clinical_release": False, "status": "unknown", "reason": "no clinical labs supplied",
        "organ_risks": {}}
    blockers = ["binding is not measured", "ADMET is in-silico only",
                "toxicity is a clinical-lab risk proxy, not an assay"]
    if not labs:
        blockers.append("no clinical labs supplied for toxicity risk")
    if parent is None:
        blockers.append("no candidate parent drug for this target")
    research_candidate = candidates[0] if candidates else None
    result = {
        "clinical_release": False,
        "status": "research_only",
        "patient": patient_id or "MRI_ST_CASE",
        "target_selection_mode": "override" if target_override else "top_spatial_score",
        "selected_target": top["gene"],
        "mri": {"tumour_volume_cm3": tumour_volume, "voxels": int(mask_data.sum()),
                "shape": list(mask_data.shape)},
        "spatial": {"tumour_spots": spatial["tumour_spots"],
                    "normal_spots": spatial["normal_spots"],
                    "targets": spatial["targets"]},
        "structure": top["structure"],
        "candidate_parent": None if parent is None else parent["parent_drug"],
        "candidates": candidates,
        "toxicity": toxicity,
        "labs_source": labs_source,
        "research_therapy_hypothesis": research_candidate,
        "therapy_recommendation": None,
        "recommendation_status": "abstain",
        "recommendation_reason": "measured binding and toxicity validation are required",
        "abstain": True,
        "blockers": blockers,
        "note": ("The top research candidate is a hypothesis. No clinical therapy "
                 "recommendation is issued without measured binding and toxicity."),
    }
    return result
