"""Transfer the public spatial reference prior to the synthetic cohort.

For each synthetic patient, report the reference-atlas compartment prior for the
patient's top-ranked target. This is a reference transfer, not a patient-specific
spatial measurement.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from onkorag.workflows.patient_target_selection import rank_targets

ROOT = Path(__file__).resolve().parents[3]
COHORT = ROOT / "experiments/synthetic-patient-cohort-1000"
PANEL = ROOT / "data/targets/target_panel.json"
PRIORS = ROOT / "experiments/spatial-reference/priors.json"
OUT = ROOT / "experiments/spatial-transfer"


def main():
    priors = {row["gene"]: row for row in json.loads(PRIORS.read_bytes())["targets"]}
    panel = json.loads(PANEL.read_bytes())["targets"]
    records = [json.loads(line) for line in (COHORT / "cohort.jsonl").read_text().splitlines() if line]
    rna = np.load(COHORT / "rna.npz")
    expression_matrix = rna["expression"]
    gene_index = {gene: index for index, gene in enumerate(rna["genes"])}
    panel_genes = [row["gene"] for row in panel if row["gene"] in gene_index]
    rows = []
    counts = {"tumor": 0, "stroma": 0, "mixed": 0, "insufficient": 0, "unavailable": 0}
    for record in records:
        expression = {gene: float(expression_matrix[record["rna_index"], gene_index[gene]])
                      for gene in panel_genes}
        top = rank_targets(panel, expression)[0]
        prior = priors.get(top["gene"], {})
        enrichment = prior.get("enrichment", "unavailable")
        counts[enrichment] = counts.get(enrichment, 0) + 1
        rows.append({
            "patient": record["synthetic_person_id"],
            "target": top["gene"],
            "target_expression_z": top["expression_z"],
            "reference_enrichment": enrichment,
            "tumor_stroma_log2_ratio": prior.get("tumor_stroma_log2_ratio"),
            "tumor_fraction_expressing": prior.get("tumor_fraction_expressing"),
            "stroma_fraction_expressing": prior.get("stroma_fraction_expressing"),
            "status": "reference_prior_only" if enrichment in ("tumor", "stroma", "mixed") else "insufficient_reference_evidence",
            "patient_specific_spatial_map": False,
            "clinical_release": False,
        })
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "synthetic-cohort.json").write_text(json.dumps({
        "clinical_release": False,
        "status": "reference_atlas_transfer",
        "reference": "Visium_Human_Breast_Cancer",
        "patients": len(rows),
        "target_enrichment_counts": counts,
        "patient_specific": False,
        "note": ("Reference-atlas compartment prior by patient target. "
                 "It does not localise expression or drug effect in these patients."),
        "rows": rows,
    }, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"patients": len(rows), "counts": counts}, indent=2))


if __name__ == "__main__":
    main()
