"""Prepare and acquire candidate-specific CellGemma receipts.

The acquisition manifest is always built. If no model snapshot/runtime is
available, the manifest is marked blocked and no response is fabricated.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from onkorag.workflows.candidate_cellgemma_bridge import condition

ROOT = Path(__file__).resolve().parents[3]
CANDIDATES = ROOT / "experiments/drug-candidates/candidates.json"
OUT = ROOT / "experiments/cellgemma-candidate-receipts"
SNAPSHOT = Path(os.environ.get("CELLGEMMA_SNAPSHOT", "data/models/cellgemma-e4b-meta")).resolve()


def manifest():
    candidates = json.loads(CANDIDATES.read_bytes())["candidates"]
    rows = []
    for candidate in candidates:
        prompt = condition(candidate)
        rows.append({
            "candidate_id": candidate["candidate_id"],
            "prompt": prompt,
            "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "receipt": f"experiments/cellgemma-candidate-receipts/{candidate['candidate_id']}.json",
            "status": "pending",
        })
    return rows


def main():
    rows = manifest()
    weights = list(SNAPSHOT.glob("*.safetensors")) + list(SNAPSHOT.glob("*.bin")) + list(SNAPSHOT.glob("*.gguf"))
    snapshot_ready = SNAPSHOT.exists() and bool(weights)
    for row in rows:
        target = ROOT / row["receipt"]
        if target.exists():
            row["status"] = "receipt_present"
        elif not snapshot_ready:
            row["status"] = "blocked_missing_model_snapshot"
        else:
            row["status"] = "ready_to_run"
    payload = {
        "clinical_release": False,
        "status": "ready" if all(row["status"] == "receipt_present" for row in rows) else "blocked",
        "snapshot": str(SNAPSHOT),
        "snapshot_ready": snapshot_ready,
        "weight_files": [path.name for path in weights],
        "candidates": rows,
        "note": "Candidate-specific receipts are not fabricated. A real CellGemma runtime is required.",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "acquisition-manifest.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": payload["status"], "snapshot_ready": snapshot_ready,
                      "candidates": len(rows), "receipts": sum(row["status"] == "receipt_present" for row in rows)}, indent=2))


if __name__ == "__main__":
    main()
