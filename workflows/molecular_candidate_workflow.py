"""Rank candidate molecules per patient using AlphaGenome and CellGemma evidence.

This is a hypothesis-prioritization workflow. It does not predict binding and
does not establish efficacy or safety.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RECOVERY = ROOT / "experiments/composite-molecular-trajectories/source-recovery"
CANDIDATES = ROOT / "experiments/drug-candidates/candidates.json"
OUT = ROOT / "experiments/molecular-candidate-workflow"


def alpha_scalar(scenario):
    scores = scenario.get("alphagenome", {}).get("scores", [])
    if not scores:
        return None
    return sum(float(row["quantile_score"]) for row in scores) / len(scores)


def cellgemma_norm(embedding):
    vector = embedding.get("vector") or []
    if not vector:
        return None
    return math.sqrt(sum(float(value) ** 2 for value in vector))


def candidate_score(candidate, alpha, cellgemma):
    toxicity = {"low": 2.0, "medium": 1.0, "high": 0.0}[candidate["toxicity_risk"]]
    property_score = toxicity + 0.5 * float(candidate["properties"]["qed"])
    if candidate["properties"]["molecular_weight"] > 500:
        property_score -= 0.25
    alpha_component = 0.25 * math.tanh(alpha) if alpha is not None else 0.0
    cellgemma_component = 0.25 * math.tanh(cellgemma / 20.0) if cellgemma is not None else 0.0
    return property_score + alpha_component + cellgemma_component, {
        "property_score": property_score,
        "alpha_component": alpha_component,
        "cellgemma_component": cellgemma_component,
    }


def main():
    scenarios = [json.loads(line) for line in (RECOVERY / "scenarios-enriched.jsonl").read_text().splitlines() if line]
    embeddings = {row["scenario_id"]: row for row in json.loads((RECOVERY / "cellgemma-baseline-embeddings.json").read_bytes())}
    candidates = json.loads(CANDIDATES.read_bytes())["candidates"]
    rankings = []
    for scenario in scenarios:
        embedding = embeddings.get(scenario["scenario_id"])
        alpha = alpha_scalar(scenario)
        cellgemma = cellgemma_norm(embedding) if embedding else None
        scored = []
        for candidate in candidates:
            score, components = candidate_score(candidate, alpha, cellgemma)
            scored.append({"candidate_id": candidate["candidate_id"],
                           "operation": candidate["operation"],
                           "toxicity_risk": candidate["toxicity_risk"],
                           "priority": score,
                           "components": components,
                           "binding_status": "not_measured"})
        scored.sort(key=lambda row: (-row["priority"], row["candidate_id"]))
        rankings.append({
            "scenario_id": scenario["scenario_id"],
            "donor": scenario["molecular_parent"]["patient_id"],
            "alpha": {"value": alpha, "available": alpha is not None,
                      "source": "alphagenome-feature-table", "score_count": len(scenario["alphagenome"]["scores"])},
            "cellgemma": {"embedding_norm": cellgemma, "available": cellgemma is not None,
                          "source": "cellgemma-baseline-embeddings",
                          "feature_class": embedding.get("feature_class") if embedding else None},
            "candidates": scored,
        })
    payload = {"clinical_release": False, "status": "hypothesis_prioritization_only",
               "patients": len(rankings), "candidates": len(candidates),
               "alpha_available": sum(row["alpha"]["available"] for row in rankings),
               "cellgemma_available": sum(row["cellgemma"]["available"] for row in rankings),
               "rankings": rankings,
               "note": "Priority blends candidate property triage with AlphaGenome and CellGemma evidence; binding is not measured."}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rankings.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: payload[k] for k in ("patients", "candidates", "alpha_available", "cellgemma_available")}, indent=2))


if __name__ == "__main__":
    main()
