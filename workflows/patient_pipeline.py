"""End-to-end research pipeline for a single FHIR Bundle."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from onkorag.workflows.patient_target_selection import rank_targets
from onkorag.workflows.target_candidate_gap import assess as assess_gap
from onkorag.workflows.toxicology_model import assess as assess_toxicity

ROOT = Path(__file__).resolve().parents[3]
COHORT = ROOT / "experiments/synthetic-patient-cohort-1000/cohort.jsonl"
RNA = ROOT / "experiments/synthetic-patient-cohort-1000/rna.npz"
PANEL = ROOT / "data/targets/target_panel.json"
PACLITAXEL_DOCKING = ROOT / "experiments/docking-harness/candidate-docking.json"
PACLITAXEL_BRIDGE = ROOT / "experiments/molecular-candidate-workflow/cellgemma-bridge.json"
TARGET_LIBRARY = ROOT / "experiments/target-candidate-library/candidates.json"
TARGET_BRIDGE = ROOT / "experiments/target-candidate-library/cellgemma.json"
ADMET = ROOT / "experiments/admet-triage/admet.json"
FOLD_CACHE = ROOT / "experiments/fold-cache/index.json"
LOINC = {"718-7": "hemoglobin_g_dl", "6690-2": "wbc_10_3_ul", "777-3": "platelets_10_3_ul",
         "2160-0": "creatinine_mg_dl", "1742-6": "alt_u_l", "1920-5": "ast_u_l",
         "1975-2": "bilirubin_mg_dl", "2345-7": "glucose_mg_dl",
         "2951-2": "sodium_mmol_l", "2823-3": "potassium_mmol_l"}


def _entries(bundle):
    return [entry.get("resource", {}) for entry in bundle.get("entry", []) if isinstance(entry, dict)]


def _patient(bundle):
    return next((resource for resource in _entries(bundle) if resource.get("resourceType") == "Patient"), {})


def _labs(bundle):
    labs = {}
    for resource in _entries(bundle):
        if resource.get("resourceType") != "Observation":
            continue
        code = ((resource.get("code") or {}).get("coding") or [{}])[0].get("code")
        value = (resource.get("valueQuantity") or {}).get("value")
        if code in LOINC and isinstance(value, (int, float)) and not isinstance(value, bool):
            labs[LOINC[code]] = float(value)
    return labs


def _ftv(bundle):
    rows = []
    for resource in _entries(bundle):
        if resource.get("resourceType") != "Observation":
            continue
        text = ((resource.get("code") or {}).get("text") or "").lower()
        value = (resource.get("valueQuantity") or {}).get("value")
        if ("ftv" in text or "tumor" in text or "tumour" in text) and isinstance(value, (int, float)):
            rows.append({"date": resource.get("effectiveDateTime"), "ftv_cm3": float(value)})
    return sorted(rows, key=lambda row: row.get("date") or "")


def _synthetic(patient_id):
    records = [json.loads(line) for line in COHORT.read_text().splitlines() if line]
    record = next((row for row in records if row["synthetic_person_id"] == patient_id), None)
    if record is None:
        return None, None, None
    panel = json.loads(PANEL.read_bytes())["targets"]
    rna = np.load(RNA)
    expression = {gene: float(value) for gene, value in zip(rna["genes"], rna["expression"][record["rna_index"]])}
    targets = rank_targets(panel, expression)[:5]
    return record, targets, expression


def _candidates(targets):
    top = targets[0]["gene"] if targets else None
    docking = {row["candidate_id"]: row for row in json.loads(PACLITAXEL_DOCKING.read_bytes())["candidates"]}
    bridge = {row["candidate_id"]: row for row in json.loads(PACLITAXEL_BRIDGE.read_bytes())["candidates"]}
    admet = {row["candidate_id"]: row for row in json.loads(ADMET.read_bytes())["rows"]}
    if top in ("TUBB", "TUBB1"):
        rows = []
        for candidate_id, dock in sorted(docking.items(), key=lambda item: item[1]["best_affinity_kcal_mol"]):
            evidence = bridge.get(candidate_id, {})
            rows.append({"candidate_id": candidate_id, "source": "paclitaxel-analog-library",
                         "docking_affinity_kcal_mol": dock["best_affinity_kcal_mol"],
                         "cellgemma_status": evidence.get("cellgemma_status", "unavailable"),
                         "cellgemma_similarity": evidence.get("cellgemma_similarity"),
                         "admet_risk": admet.get(candidate_id, {}).get("risk"),
                         "binding_status": "not_measured"})
        return rows, "paclitaxel-analog-library"
    target_rows = json.loads(TARGET_LIBRARY.read_bytes())["rows"]
    target_bridge = {row["candidate_id"]: row for row in json.loads(TARGET_BRIDGE.read_bytes())["rows"]}
    rows = []
    for row in target_rows:
        if row["patient_target"] != top:
            continue
        evidence = target_bridge.get(row["candidate_id"], {})
        rows.append({"candidate_id": row["candidate_id"], "source": "target-candidate-library",
                     "docking_affinity_kcal_mol": None,
                     "cellgemma_status": evidence.get("cellgemma_status", "unavailable"),
                     "cellgemma_similarity": evidence.get("cellgemma_similarity"),
                     "admet_risk": admet.get(row["candidate_id"], {}).get("risk"),
                     "binding_status": "not_measured"})
    return rows, "target-candidate-library"


def _fold_status(target):
    data = json.loads(FOLD_CACHE.read_bytes())
    rows = [row for row in data["rows"] if row.get("gene") == target]
    if rows:
        return {"status": "cached", "matches": len(rows), "cif": rows[0]["cif"]}
    return {"status": "fold_required", "matches": 0, "cif": None}


def run_bundle(bundle):
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        raise ValueError("FHIR Bundle required")
    patient = _patient(bundle)
    patient_id = str(patient.get("id") or "unknown")
    labs = _labs(bundle)
    ftv = _ftv(bundle)
    record, targets, expression = _synthetic(patient_id)
    toxicity = assess_toxicity(labs) if labs else {"clinical_release": False,
                                                   "status": "unknown",
                                                   "reason": "no non-oncological labs",
                                                   "organ_risks": {}}
    if targets:
        candidates, library = _candidates(targets)
        gap = assess_gap(targets)
        alpha = {"status": "synthetic_scalar", "value": record["molecular_features"]["A_alphagenome_synthetic"]}
        fold = _fold_status(gap["top_target"])
        cellgemma = {"status": "candidate_receipts_available",
                     "available": sum(row["cellgemma_status"] == "available" for row in candidates),
                     "candidates": len(candidates)}
    else:
        targets, candidates, library = [], [], "unavailable"
        gap = {"status": "no_patient_rna", "abstain": True, "reason": "FHIR bundle has no supported RNA vector"}
        alpha = {"status": "missing", "value": None}
        fold = {"status": "not_requested", "matches": 0, "cif": None}
        cellgemma = {"status": "not_requested", "available": 0, "candidates": 0}
    blockers = ["no measured binding for any candidate", "ADMET is in-silico only",
                "toxicity is a clinical-lab risk proxy, not an assay",
                "no real-patient outcome validation"]
    if gap.get("abstain"):
        blockers.append(gap.get("reason") or "target selection abstained")
    output = {
        "clinical_release": False,
        "status": "research_pipeline_complete",
        "patient": {"id": patient_id, "synthetic": record is not None,
                    "labs": labs, "ftv": ftv},
        "stages": {
            "fhir": {"status": "parsed", "resources": len(_entries(bundle))},
            "alphagenome": alpha,
            "boltz": fold,
            "target_selection": {"status": "hypothesis_only" if targets else "missing", "targets": targets},
            "cellgemma": cellgemma,
            "toxicity": toxicity,
        },
        "target_candidate_gap": gap,
        "candidate_library": library,
        "candidates": candidates,
        "recommendation": None,
        "abstain": True,
        "blockers": blockers,
        "visualizations": {
            "ftv": ftv,
            "toxicity": toxicity.get("organ_risks", {}),
            "candidate_count": len(candidates),
        },
        "note": "Research-only. No treatment recommendation is produced.",
    }
    return output
