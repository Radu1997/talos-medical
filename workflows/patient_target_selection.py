"""Patient-specific target ranking from RNA, variants and AlphaGenome evidence."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PANEL = ROOT / "data/targets/target_panel.json"
OUT = ROOT / "experiments/patient-target-selection"


def zscores(values):
    present = [value for value in values if value is not None]
    if not present:
        return [None for _ in values]
    mean = sum(present) / len(present)
    variance = sum((value - mean) ** 2 for value in present) / len(present)
    sd = variance ** 0.5
    return [((value - mean) / sd if value is not None and sd > 0 else None) for value in values]


def rank_targets(panel, expression, variant_genes=(), alpha_by_gene=None):
    variant_genes = set(variant_genes)
    alpha_by_gene = alpha_by_gene or {}
    values = [expression.get(row["gene"]) for row in panel]
    z = zscores(values)
    ranked = []
    for row, value, zscore in zip(panel, values, z):
        variant = row["gene"] in variant_genes
        alpha = alpha_by_gene.get(row["gene"])
        score = (zscore or 0.0) + (1.0 if variant else 0.0) + (0.5 * alpha if alpha is not None else 0.0)
        evidence = "expression_only"
        if variant and alpha is not None:
            evidence = "expression_variant_alphagenome"
        elif variant:
            evidence = "expression_variant"
        elif alpha is not None:
            evidence = "expression_alphagenome"
        ranked.append({
            "gene": row["gene"],
            "target_class": row["class"],
            "rationale": row["rationale"],
            "expression": value,
            "expression_z": zscore,
            "variant_evidence": variant,
            "alphagenome_score": alpha,
            "priority": score,
            "evidence_status": evidence,
            "clinical_release": False,
            "status": "hypothesis_only",
        })
    ranked.sort(key=lambda item: (-item["priority"], item["gene"]))
    return ranked


def load_expression(path):
    rows = json.loads(Path(path).read_bytes())
    return {row[1]: float(row[2]) for row in rows if len(row) >= 3}


def main():
    panel = json.loads(PANEL.read_bytes())["targets"]
    scenarios = [json.loads(line) for line in
                 (ROOT / "experiments/composite-molecular-trajectories/source-recovery/scenarios-enriched.jsonl").read_text().splitlines() if line]
    rankings = []
    for scenario in scenarios:
        expression = load_expression(ROOT / scenario["measured_parent_expression"]["source"])
        scores = scenario.get("alphagenome", {}).get("scores", [])
        genes = {row["gene"] for row in scores}
        alpha = {}
        for row in scores:
            alpha.setdefault(row["gene"], []).append(float(row["quantile_score"]))
        alpha = {gene: sum(values) / len(values) for gene, values in alpha.items()}
        ranked = rank_targets(panel, expression, genes, alpha)
        rankings.append({
            "donor": scenario["molecular_parent"]["patient_id"],
            "scenario_id": scenario["scenario_id"],
            "targets": ranked,
            "top_target": ranked[0]["gene"] if ranked else None,
            "evidence_status": ranked[0]["evidence_status"] if ranked else "none",
            "clinical_release": False,
        })
    payload = {
        "clinical_release": False,
        "status": "target_hypotheses_only",
        "panel_version": json.loads(PANEL.read_bytes())["panel_version"],
        "donors": len(rankings),
        "top_targets": [{row["donor"]: row["top_target"]} for row in rankings],
        "rankings": rankings,
        "note": "Target priorities are expression/variant/AlphaGenome hypotheses, not validated dependencies.",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "rankings.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"donors": len(rankings), "panel": len(panel),
                      "top_examples": [row["top_target"] for row in rankings[:5]]}, indent=2))


if __name__ == "__main__":
    main()
