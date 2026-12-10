"""Bridge candidate docking and CellGemma candidate-condition evidence.

The bridge constructs exact CellGemma prompts and combines docking with a
candidate-specific CellGemma response only when a real receipt exists. If no
receipt exists, it abstains instead of substituting a projection score.
"""
from __future__ import annotations

import json
import math
from pathlib import Path


def condition(candidate, cell_line="HS-578T", concentration_uM=0.5):
    smiles = candidate.get("smiles")
    if not smiles:
        raise ValueError("candidate SMILES required")
    return (f"Drug name: {candidate['candidate_id']}\n"
            f"Drug SMILES: {smiles}\n"
            f"Concentration: {concentration_uM} uM\n"
            f"Cell line: {cell_line}")


def _change(receipt):
    values = receipt.get("log_expression_change")
    if not isinstance(values, list) or not values:
        raise ValueError("CellGemma receipt has no log_expression_change")
    return [float(value) for value in values]


def integrate(candidate, docking_affinity, reference_receipt=None, candidate_receipt=None,
              cell_line="HS-578T", concentration_uM=0.5):
    prompt = condition(candidate, cell_line, concentration_uM)
    result = {
        "candidate_id": candidate["candidate_id"],
        "docking_affinity_kcal_mol": docking_affinity,
        "cellgemma_prompt": prompt,
        "cellgemma_status": "unavailable",
        "cellgemma_similarity": None,
        "integrated_priority": None,
        "abstain": True,
        "reason": "no candidate-specific CellGemma receipt",
    }
    if candidate_receipt is None or reference_receipt is None:
        return result
    candidate_change = _change(candidate_receipt)
    reference_change = _change(reference_receipt)
    if len(candidate_change) != len(reference_change):
        raise ValueError("CellGemma response axes differ")
    numerator = sum(left * right for left, right in zip(candidate_change, reference_change))
    left_norm = math.sqrt(sum(value * value for value in candidate_change))
    right_norm = math.sqrt(sum(value * value for value in reference_change))
    similarity = numerator / (left_norm * right_norm) if left_norm and right_norm else 0.0
    result.update({
        "cellgemma_status": "available",
        "cellgemma_similarity": similarity,
        "integrated_priority": ((-float(docking_affinity)) + 2.0 * similarity
                                if docking_affinity is not None else None),
        "abstain": docking_affinity is None,
        "reason": None if docking_affinity is not None else "no docking for this target candidate",
    })
    return result


def main():
    root = Path(__file__).resolve().parents[3]
    candidates = json.loads((root / "experiments/drug-candidates/candidates.json").read_bytes())["candidates"]
    docking = json.loads((root / "experiments/docking-harness/candidate-docking.json").read_bytes())["candidates"]
    scores = {row["candidate_id"]: row["best_affinity_kcal_mol"] for row in docking}
    reference_path = root / "experiments/composite-molecular-trajectories/e4b-hs578t-matched-1024-receipt.json"
    reference = json.loads(reference_path.read_bytes()) if reference_path.exists() else None
    rows = []
    for candidate in candidates:
        receipt_path = root / "experiments/cellgemma-candidate-receipts" / (candidate["candidate_id"] + ".json")
        receipt = json.loads(receipt_path.read_bytes()) if receipt_path.exists() else None
        rows.append(integrate(candidate, scores.get(candidate["candidate_id"]),
                              reference_receipt=reference, candidate_receipt=receipt))
    output = {"clinical_release": False, "status": "candidate_cellgemma_bridge",
              "reference_receipt": str(reference_path.relative_to(root)) if reference else None,
              "candidates": rows,
              "note": "Candidate-specific CellGemma receipts are used when present; otherwise the bridge abstains."}
    out = root / "experiments/molecular-candidate-workflow/cellgemma-bridge.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"candidates": len(rows), "available": sum(row["cellgemma_status"] == "available" for row in rows),
                      "abstain": sum(row["abstain"] for row in rows)}, indent=2))


if __name__ == "__main__":
    main()
