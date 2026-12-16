"""Patient-specific mRNA vaccine design and hybrid treatment simulation.

Integrates:
  - AlphaGenome regulatory scores for the patient's variants;
  - Boltz canonical-structure pLDDT at mutation residues;
  - CellGemma candidate-response receipts;
  - mhcflurry class-I binding predictions.

All outputs are research hypotheses. No peptide, construct or response is
presented as experimentally validated.
"""
from __future__ import annotations

import csv
import json
import math
import os
from pathlib import Path

import numpy as np

from onkorag.workflows.candidate_cellgemma_bridge import integrate
from onkorag.workflows.drug_candidate_generator import generate

ROOT = Path(__file__).resolve().parents[3]
VARIANTS = ROOT / "data/synthetic-dna-generation/variants"
SCENARIOS = ROOT / "experiments/hybrid-vaccine-scenarios/scenarios.jsonl"
STRUCTURES = ROOT / "experiments/protein-structures/index.json"
RECEIPTS = ROOT / "experiments/cellgemma-target-analogs"
PARENTS = ROOT / "data/targets/target_candidate_parents.json"
COHORT = ROOT / "experiments/synthetic-patient-cohort-1000"
CELLGEMMA_REFERENCE = ROOT / "experiments/composite-molecular-trajectories/e4b-hs578t-matched-1024-receipt.json"
ISPY2_PREDICTIONS = ROOT / "experiments/ispy2-trajectory-interactions/clinical/predictions.json"
CELLULAR_IC50 = ROOT / "data/covalent-pipeline/cellular-ic50.json"
HERG_TABLE = ROOT / "data/toxicity/herg.tab"
TOXICITY_CALIBRATION = ROOT / "experiments/toxicity-calibration-20261128/summary.json"


def _scenario(scenario_id):
    for line in SCENARIOS.read_text().splitlines():
        row = json.loads(line)
        if row["scenario_id"] == scenario_id:
            return row
    raise ValueError("scenario not found")


def _variant_records():
    records = []
    for directory in VARIANTS.iterdir():
        mapping_path = directory / "protein-mapping.json"
        if not mapping_path.is_file():
            continue
        try:
            mapping = json.loads(mapping_path.read_text())["mapping"]
        except Exception:
            continue
        gene = mapping.get("gene")
        ref = mapping.get("reference_protein")
        position = mapping.get("residue")
        amino = mapping.get("amino_acids", "")
        if not ref or not position or "/" not in amino:
            continue
        reference, alternate = amino.split("/")
        if ref[position - 1] != reference:
            continue
        mutant = ref[:position - 1] + alternate + ref[position:]
        alpha = None
        alpha_path = directory / "alphagenome.json"
        if alpha_path.is_file():
            try:
                values = json.loads(alpha_path.read_text())["regulatory_prediction"]["modalities"]["RNA_SEQ"]
                alpha = float(values["quantile_score"])
            except Exception:
                pass
        records.append({"key": directory.name, "gene": gene, "position": position,
                        "reference": ref, "mutant": mutant, "reference_protein": ref,
                        "mutation": amino, "alpha_rna_seq": alpha})
    return records


def _boltz_plddt(gene, position):
    import gemmi
    rows = [row for row in json.loads(STRUCTURES.read_bytes())["structures"]
            if row.get("gene") == gene and row.get("cif")]
    if not rows:
        return None
    row = max(rows, key=lambda item: item.get("mean_plddt") or 0)
    try:
        structure = gemmi.read_structure(str(ROOT / row["cif"]))
        for residue in structure[0][0]:
            if residue.seqid.num == position:
                for atom in residue:
                    if atom.name == "CA":
                        return {"job_id": row["job_id"], "plddt": float(atom.b_iso),
                                "mean_plddt": row.get("mean_plddt")}
    except Exception:
        return {"job_id": row["job_id"], "plddt": None, "mean_plddt": row.get("mean_plddt")}
    return {"job_id": row["job_id"], "plddt": None, "mean_plddt": row.get("mean_plddt")}


def select_neoantigens(alleles, max_peptides=10, max_ic50=500.0):
    os.environ.setdefault("MHCFLURRY_DATA_DIR", str(ROOT / ".mhcflurry-data"))
    from mhcflurry import Class1AffinityPredictor
    predictor = Class1AffinityPredictor.load()
    variants = _variant_records()
    peptides, meta = [], {}
    for variant in variants:
        ref, mutant, position = variant["reference_protein"], variant["mutant"], variant["position"]
        for start in range(max(0, position - 9), min(len(ref) - 9, position - 1) + 1):
            peptide = mutant[start:start + 9]
            wild = ref[start:start + 9]
            if len(peptide) == 9 and start < position <= start + 9:
                peptides.append((peptide, wild))
                meta[(peptide, wild)] = (variant, start + 1)
    peptides = list(dict.fromkeys(peptides))
    rows = []
    for allele in alleles:
        mutant_vals = predictor.predict(allele=allele, peptides=[p[0] for p in peptides])
        wild_vals = predictor.predict(allele=allele, peptides=[p[1] for p in peptides])
        for (peptide, wild), mutant_ic50, wild_ic50 in zip(peptides, mutant_vals, wild_vals):
            if not (mutant_ic50 <= max_ic50 and mutant_ic50 < wild_ic50 / 2):
                continue
            variant, start = meta[(peptide, wild)]
            rows.append({
                "gene": variant["gene"], "variant_key": variant["key"],
                "mutation": variant["mutation"], "residue": variant["position"],
                "peptide": peptide, "wild_type_peptide": wild, "start": start,
                "hla": allele, "ic50_nM": float(mutant_ic50), "wild_type_ic50_nM": float(wild_ic50),
                "alpha_rna_seq_signed_quantile": variant["alpha_rna_seq"],
                "boltz": _boltz_plddt(variant["gene"], variant["position"]),
            })
    rows.sort(key=lambda row: (row["ic50_nM"], -abs(row["alpha_rna_seq_signed_quantile"] or 0)))
    selected, seen = [], set()
    for row in rows:
        if row["peptide"] in seen:
            continue
        seen.add(row["peptide"])
        selected.append(row)
        if len(selected) >= max_peptides:
            break
    return selected


# Most-frequent human codons; an in-silico design, not a synthesis-optimized sequence.
CODONS = {
    "A": "GCC", "R": "AGA", "N": "AAC", "D": "GAC", "C": "TGC", "Q": "CAG", "E": "GAG",
    "G": "GGC", "H": "CAC", "I": "ATC", "L": "CTG", "K": "AAG", "M": "ATG", "F": "TTC",
    "P": "CCC", "S": "AGC", "T": "ACC", "W": "TGG", "Y": "TAC", "V": "GTG", "*": "TGA",
}
SIGNAL_PEPTIDE = "MDAMKRGLCCVLLLCGAVFVSPS"


def design_construct(neoantigens):
    epitopes = [row["peptide"] for row in neoantigens]
    cassette = SIGNAL_PEPTIDE + "".join(epitope + "AAY" for epitope in epitopes)
    coding = "".join(CODONS.get(amino, "NNN") for amino in cassette)
    gc = (coding.count("G") + coding.count("C")) / max(1, len(coding))
    return {
        "signal_peptide": SIGNAL_PEPTIDE,
        "epitopes": epitopes,
        "linker": "AAY",
        "cassette_amino_acid": cassette,
        "coding_sequence_dna": coding,
        "coding_nt": len(coding),
        "gc_content": gc,
        "mhc_class": "MHC-I only; class-II epitopes not included",
        "cap": "Cap1", "five_prime_utr": "human alpha-globin", "three_prime_utr": "human alpha-globin",
        "poly_a_nt": 110, "delivery": "ionizable lipid nanoparticle",
        "codon_usage": "human-preferred codons; not experimentally optimized",
        "estimated_mrna_nt": len(coding) + 100 + 110,
        "status": "in_silico_design_not_synthesized",
    }


def cellgemma_candidate(target):
    parents = json.loads(PARENTS.read_bytes())["targets"]
    parent = next((row for row in parents if row["patient_target"] == target), None)
    if parent is None:
        return {"status": "no_parent"}
    reference = json.loads(CELLGEMMA_REFERENCE.read_bytes())
    rows = []
    for candidate in generate(parent["parent_smiles"], limit=8):
        receipt_path = RECEIPTS / (parent["parent_drug"] + "-" + candidate["candidate_id"] + ".json")
        if not receipt_path.is_file():
            continue
        receipt = json.loads(receipt_path.read_text())
        bridge = integrate({"candidate_id": candidate["candidate_id"], "smiles": candidate["smiles"]},
                           None, reference_receipt=reference, candidate_receipt=receipt)
        rows.append({"candidate_id": candidate["candidate_id"], "operation": candidate["operation"],
                     "cellgemma_status": bridge["cellgemma_status"],
                     "cellgemma_similarity": bridge["cellgemma_similarity"],
                     "stop_reason": receipt.get("stop_reason"), "receipt": str(receipt_path.relative_to(ROOT))})
    rows.sort(key=lambda row: -(row["cellgemma_similarity"] or 0))
    return rows[0] if rows else {"status": "no_receipt"}


def _alpha_antigen_factor(neoantigens):
    if not neoantigens:
        return 1.0
    values = [float(np.clip(1.0 + 0.35 * row["alpha_rna_seq_signed_quantile"], 0.5, 1.5))
              for row in neoantigens if row["alpha_rna_seq_signed_quantile"] is not None]
    return float(np.mean(values)) if values else 1.0


def _boltz_target_engagement_factor(structure):
    if not structure:
        return 1.0
    return float(np.clip(float(structure.get("mean_plddt") or 0.0) / 70.0, 0.5, 1.3))


def _cellgemma_factor(candidate):
    if not candidate or candidate.get("cellgemma_status") != "available":
        return 1.0
    return float(np.clip(0.5 + float(candidate.get("cellgemma_similarity") or 0.0), 0.5, 1.5))


def calibration_audit():
    reference = {}
    try:
        records = json.loads(ISPY2_PREDICTIONS.read_text())["records"]
        by_patient = {}
        for record in records:
            by_patient.setdefault(record["patient"], {})[record["time"]] = record["measured"]
        ratios = [rows[3.0] / rows[1.0] for rows in by_patient.values()
                  if rows.get(1.0) and rows.get(3.0) and rows[1.0] > 0]
        ratios.sort()
        reference["ispy2_measured_ftv"] = {
            "n_patients": len(ratios),
            "median_visit3_over_visit1": ratios[len(ratios) // 2] if ratios else None,
            "pcr_proxy_fraction_below_0.1": (sum(value < 0.1 for value in ratios) / len(ratios)) if ratios else None,
            "note": "measured neoadjuvant FTV; different regimen and population from VAX-00000",
        }
    except Exception as exc:
        reference["ispy2_measured_ftv"] = {"status": "unavailable", "reason": str(exc)}
    try:
        drugs = json.loads(CELLULAR_IC50.read_text())["drugs"]
        reference["cellular_ic50"] = {"drugs": sorted(drugs), "lapatinib_present": "lapatinib" in drugs}
    except Exception:
        reference["cellular_ic50"] = {"drugs": [], "lapatinib_present": False}
    try:
        with HERG_TABLE.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.reader(handle, delimiter="\t"))
        header = rows[0]
        drug_index = header.index("Drug")
        label_index = header.index("Y")
        lapatinib = next((row[label_index] for row in rows[1:]
                          if any(cell.strip().upper() == "LAPATINIB" for cell in row[:drug_index + 1])), None)
        reference["herg"] = {"lapatinib_measured_blocker": lapatinib == "1.0",
                             "label": lapatinib}
    except Exception:
        reference["herg"] = {"lapatinib_measured_blocker": None, "label": None}
    try:
        toxicity = json.loads(TOXICITY_CALIBRATION.read_text())
        reference["toxicity_calibration"] = {
            "n_drugs": toxicity.get("ames", {}).get("metrics", {}).get("n"),
            "ames_auc": toxicity.get("ames", {}).get("auc"),
            "dili_auc": toxicity.get("dili", {}).get("auc"),
            "herg_auc": toxicity.get("herg", {}).get("auc"),
        }
    except Exception:
        reference["toxicity_calibration"] = {"status": "unavailable"}
    return {
        "status": "not_calibrated",
        "reason": ("no measured analog IC50, vaccine immunogenicity, or patient-matched response data; "
                   "I-SPY2 and toxicity references are different populations/regimens"),
        "measured_reference": reference,
        "applied_calibration_factors": [],
        "note": "Model factors are priors; they are not calibrated to a matching measured endpoint.",
    }


def _simulate(scenario, vaccine_fitness, analog_days, prime_day, boost_day,
              alpha_factor=1.0, boltz_factor=1.0, cellgemma_factor=1.0):
    V0 = float(scenario["tumor"]["tumor_burden_cm3"])
    g = float(scenario["tumor"]["growth_rate_per_day"])
    safe_occupancy = float(scenario["drug"]["safe_target_occupancy"])
    icd = float(scenario["drug"]["immunogenic_cell_death_score"])
    drug_kill = 0.10 * safe_occupancy * boltz_factor * cellgemma_factor
    V, E = V0, 0.0
    out = []
    for step in range(0, 1501):
        day = step / 10.0
        analog_active = bool(analog_days and 0.0 <= day <= analog_days)
        immune_kill = 0.04 * E * V / max(V + 2.0, 1e-6)
        growth = g - (drug_kill if analog_active else 0.0)
        V = max(0.0, V + (growth * V - immune_kill) / 10.0)
        antigen = icd * (V / max(V0, 1e-6)) * alpha_factor
        E += (0.12 * antigen * E * (1.0 - E / 10.0) - 0.05 * E
              - 0.01 * E * V / max(V + 2.0, 1e-6)) / 10.0
        E = max(0.0, E)
        if prime_day is not None and abs(day - prime_day) < 1e-9:
            E += 2.0 * vaccine_fitness
        if boost_day is not None and abs(day - boost_day) < 1e-9:
            E += 1.0 * vaccine_fitness
        if abs(day - round(day)) < 1e-9 and round(day) in (0, 7, 14, 21, 28, 42, 60, 84, 120, 150):
            out.append({"day": int(round(day)), "volume_cm3": max(0.0, V), "t_cells": max(0.0, E)})
    return out


def target_structure(target):
    rows = [row for row in json.loads(STRUCTURES.read_bytes())["structures"]
            if row.get("gene") == target and row.get("cif")]
    return max(rows, key=lambda row: row.get("mean_plddt") or 0) if rows else None


def build(scenario_id="VAX-00000"):
    scenario = _scenario(scenario_id)
    alleles = ["HLA-A*02:01", "HLA-A*03:01", "HLA-B*07:02", "HLA-C*07:02"]
    neoantigens = select_neoantigens(alleles)
    construct = design_construct(neoantigens)
    candidate = cellgemma_candidate(scenario["tumor"]["target_gene"])
    structure = target_structure(scenario["tumor"]["target_gene"])
    alpha_factor = _alpha_antigen_factor(neoantigens)
    boltz_factor = _boltz_target_engagement_factor(structure)
    cellgemma_factor = _cellgemma_factor(candidate)
    # Vaccine fitness summarizes the selected peptide evidence and patient immune context.
    binding_quality = float(np.mean([
        max(0.0, 1.0 - row["ic50_nM"] / 500.0)
        * float(np.clip(1.0 + 0.35 * row["alpha_rna_seq_signed_quantile"], 0.5, 1.5))
        for row in neoantigens])) if neoantigens else 0.0
    immune = scenario["immune"]
    vaccine_fitness = float(np.clip(0.55 * binding_quality + 0.2 * immune["cd8_infiltration"]
                                    + 0.15 * immune["ifng_signature"] + 0.10 * immune["hla_coverage"], 0.2, 0.95))
    arms = {
        "hybrid": _simulate(scenario, vaccine_fitness, 13.0, 14.0, 28.0,
                            alpha_factor, boltz_factor, cellgemma_factor),
        "analog_only": _simulate(scenario, vaccine_fitness, 13.0, None, None,
                                 alpha_factor, boltz_factor, cellgemma_factor),
        "vaccine_only": _simulate(scenario, vaccine_fitness, None, 14.0, 28.0,
                                  alpha_factor, boltz_factor, cellgemma_factor),
        "untreated": _simulate(scenario, vaccine_fitness, None, None, None,
                               alpha_factor, boltz_factor, cellgemma_factor),
    }
    summary = {name: {"day84_cm3": next((x["volume_cm3"] for x in rows if x["day"] == 84), None),
                      "day150_cm3": next((x["volume_cm3"] for x in rows if x["day"] == 150), None),
                      "nadir_cm3": min(x["volume_cm3"] for x in rows)}
               for name, rows in arms.items()}
    # Descriptive multiplicative interaction at day 84; not a formal synergy test.
    expected = (summary["analog_only"]["day84_cm3"] * summary["vaccine_only"]["day84_cm3"]
                / summary["untreated"]["day84_cm3"])
    interaction = {"day84_expected_multiplicative_cm3": expected,
                   "day84_observed_hybrid_cm3": summary["hybrid"]["day84_cm3"],
                   "observed_over_expected": summary["hybrid"]["day84_cm3"] / expected,
                   "interpretation": "ratio <1 is greater than multiplicative; descriptive only"}
    calibration = calibration_audit()
    calibration["model_comparison"] = {
        "hybrid_day84_over_baseline": summary["hybrid"]["day84_cm3"] / float(scenario["tumor"]["tumor_burden_cm3"]),
        "measured_ispy2_median_visit3_over_visit1": calibration["measured_reference"]
        .get("ispy2_measured_ftv", {}).get("median_visit3_over_visit1"),
        "note": "not a like-for-like calibration: different regimen, population and endpoint",
    }
    return {
        "clinical_release": False,
        "status": "research_only",
        "scenario_id": scenario_id,
        "target": scenario["tumor"]["target_gene"],
        "patient": {
            "scenario_id": scenario_id,
            "hla_alleles": alleles,
            "variants": list({(row["gene"], row["mutation"], row["residue"]): {
                "gene": row["gene"], "mutation": row["mutation"], "residue": row["residue"]}
                for row in neoantigens}.values()),
        },
        "toxicity": {
            "parent_measured_herg_blocker": calibration["measured_reference"].get("herg", {}).get("lapatinib_measured_blocker"),
            "analog_toxicity_mechanism": scenario["drug"]["toxicity_mechanism"],
            "analog_herg_margin": scenario["drug"]["herg_margin"],
            "analog_hepatic_liability": scenario["drug"]["hepatic_liability"],
            "safe_dose_uM": scenario["drug"]["safe_dose_uM"],
            "mtd_uM": scenario["drug"]["analog_mtd_uM"],
            "vaccine_toxicity": "not_measured",
            "combined_toxicity": "not_measured",
        },
        "vaccine": {
            "design": construct,
            "neoantigens": neoantigens,
            "binding_predictor": "mhcflurry Class1AffinityPredictor",
            "fit": vaccine_fitness,
            "note": "Peptide binding, construct and schedule are in-silico hypotheses.",
        },
        "alphagenome": {
            "source": "data/synthetic-dna-generation/variants/*/alphagenome.json",
            "mean_abs_rna_seq_signed_quantile": float(np.mean([abs(row["alpha_rna_seq_signed_quantile"]) for row in neoantigens
                                                               if row["alpha_rna_seq_signed_quantile"] is not None]))
            if neoantigens else None,
            "mean_signed_rna_seq_signed_quantile": float(np.mean([row["alpha_rna_seq_signed_quantile"] for row in neoantigens
                                                                 if row["alpha_rna_seq_signed_quantile"] is not None]))
            if neoantigens else None,
            "score_convention": "signed quantile score; sign indicates direction, absolute value used for prioritisation",
            "used_for": "regulatory prioritisation, not peptide immunogenicity",
        },
        "boltz": {
            "target": structure,
            "target_engagement_factor": boltz_factor,
            "used_for": "target pLDDT modulates analog target engagement; canonical structure, not mutant folding",
        },
        "cellgemma": candidate,
        "factors": {
            "alpha_antigen_abundance": alpha_factor,
            "boltz_target_engagement": boltz_factor,
            "cellgemma_analog_response": cellgemma_factor,
            "applied_to_simulation": True,
        },
        "calibration": calibration,
        "simulation": {
            "arms": arms,
            "summary": summary,
            "interaction": interaction,
            "assumptions": [
                "tumour growth is exponential with the scenario growth rate",
                "analog effect is proportional to safe-dose target occupancy",
                "vaccine T-cell response is a reduced-order model, not measured",
                "no resistance, no immune escape, no combination toxicity assay",
            ],
        },
        "therapy_recommendation": None,
        "abstain": True,
        "blockers": ["no measured peptide immunogenicity", "no measured vaccine response",
                     "no measured binding or toxicity assay"],
    }
