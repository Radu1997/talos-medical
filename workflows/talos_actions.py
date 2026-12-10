"""Dashboard actions for fold-cache lookup and computational candidate generation."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from onkorag.workflows.drug_candidate_generator import generate

ROOT = Path(__file__).resolve().parents[3]
PARENTS = ROOT / "data/targets/target_candidate_parents.json"
FOLD_CACHE = ROOT / "experiments/fold-cache/index.json"
JOBS = ROOT / "experiments/talos-jobs"
TARGETS = {"MTOR", "ESR1", "ERBB2", "BRCA1", "PARP1", "TUBB", "TUBB1"}


def _parent(target):
    data = json.loads(PARENTS.read_bytes())
    return next((row for row in data["targets"] if row["patient_target"] == target), None)


def fold_target(target):
    target = str(target or "").upper()
    if target not in TARGETS:
        raise ValueError("Unsupported target")
    data = json.loads(FOLD_CACHE.read_bytes())
    rows = [row for row in data["rows"] if row.get("gene") == target]
    if rows:
        return {"clinical_release": False, "status": "cached", "target": target,
                "matches": len(rows), "cif": rows[0]["cif"], "worker": "boltz",
                "note": "Reused a cached Boltz fold; no new folding job was started."}
    JOBS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = JOBS / f"fold-{target}-{stamp}.json"
    payload = {"clinical_release": False, "status": "queued", "target": target,
               "worker": "boltz", "reason": "No local Boltz worker is configured.",
               "created_at": stamp}
    path.write_text(json.dumps(payload, indent=2) + "\n")
    return {**payload, "job": str(path.relative_to(ROOT)),
            "note": "Request recorded; folding itself was not run."}


def generate_candidates(target, limit=8):
    target = str(target or "").upper()
    parent = _parent(target)
    if parent is None:
        return {"clinical_release": False, "status": "no_parent_drug", "target": target,
                "candidates": [], "note": "No parent drug is registered for this target."}
    rows = generate(parent["parent_smiles"], limit=limit)
    candidates = []
    for row in rows:
        candidates.append({"candidate_id": row["candidate_id"], "parent_drug": parent["parent_drug"],
                           "target": target, "operation": row["operation"], "smiles": row["smiles"],
                           "molecular_weight": row.get("properties", {}).get("molecular_weight"),
                           "logp": row.get("properties", {}).get("logp"),
                           "qed": row.get("properties", {}).get("qed"),
                           "toxicity_risk": row.get("toxicity_risk"),
                           "binding_status": "not_measured", "cellgemma_status": "not_run"})
    payload = {"clinical_release": False, "status": "generated", "target": target,
               "parent_drug": parent["parent_drug"], "candidates": candidates,
               "note": "Computational analogs; no chemical synthesis or binding assay was performed."}
    JOBS.mkdir(parents=True, exist_ok=True)
    path = JOBS / f"candidates-{target}.json"
    path.write_text(json.dumps(payload, indent=2) + "\n")
    return {**payload, "job": str(path.relative_to(ROOT))}
