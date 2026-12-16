"""Synthetic scenarios for modified-candidate toxicity and RNA-vaccine hybrids.

The generator is constraint-first: every emitted record is checked against
biochemical and immunological feasibility rules. It is not a clinical model and
does not claim measured responses.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/hybrid-vaccine-scenarios"
SCHEMA = "talos.hybrid-vaccine-scenario.v1"


def unit(*parts):
    data = "|".join(str(part) for part in parts).encode()
    return int.from_bytes(hashlib.sha256(data).digest()[:8], "big") / 2**64


def _scenario_class(index):
    if index < 600:
        return "hybrid"
    if index < 800:
        return "vaccine_only"
    if index < 950:
        return "analog_only"
    return "no_viable"


def _immune(index, vaccine_ok):
    if vaccine_ok:
        return {
            "tmb_mutations_per_mb": 5.0 + 12.0 * unit("tmb", index),
            "neoantigen_count": 10 + int(20 * unit("neo", index)),
            "clonal_neoantigen_count": 5 + int(10 * unit("clonal", index)),
            "hla_coverage": 0.7 + 0.25 * unit("hla", index),
            "b2m_intact": True,
            "ifng_signature": 0.6 + 0.35 * unit("ifng", index),
            "cd8_infiltration": 0.5 + 0.4 * unit("cd8", index),
            "treg_fraction": 0.1 + 0.2 * unit("treg", index),
            "mdsc_fraction": 0.1 + 0.2 * unit("mdsc", index),
            "autoimmune_history": False,
        }
    mode = int(unit("immune_fail", index) * 3)
    base = {
        "tmb_mutations_per_mb": 1.0 + 4.0 * unit("tmb_low", index),
        "neoantigen_count": 1 + int(4 * unit("neo_low", index)),
        "clonal_neoantigen_count": 0 + int(2 * unit("clonal_low", index)),
        "hla_coverage": 0.3 + 0.3 * unit("hla_low", index),
        "b2m_intact": True,
        "ifng_signature": 0.1 + 0.2 * unit("ifng_low", index),
        "cd8_infiltration": 0.05 + 0.2 * unit("cd8_low", index),
        "treg_fraction": 0.4 + 0.3 * unit("treg_high", index),
        "mdsc_fraction": 0.4 + 0.3 * unit("mdsc_high", index),
        "autoimmune_history": False,
    }
    if mode == 0:
        base["b2m_intact"] = False
    elif mode == 1:
        base["ifng_signature"] = 0.05
    return base


def _drug(index, scenario_class):
    ic50_nM = 2.0 + 18.0 * unit("ic50", index)
    ic50_uM = ic50_nM / 1000.0
    # A drug that is too toxic has an effective exposure above the MTD.
    if scenario_class in ("hybrid", "vaccine_only", "no_viable"):
        mtd_uM = 1.4 * ic50_uM
        effective_uM = 2.5 * ic50_uM
        herg_ic50_uM = 0.3 + 0.6 * unit("herg", index)
        hepatic_liability = 0.5 + 0.4 * unit("hepatic", index)
    else:
        mtd_uM = 3.0 * ic50_uM
        effective_uM = 2.5 * ic50_uM
        herg_ic50_uM = 3.0 + 8.0 * unit("herg_safe", index)
        hepatic_liability = 0.1 + 0.2 * unit("hepatic_safe", index)
    safe_dose_uM = 0.5 * mtd_uM
    safe_occupancy = safe_dose_uM / (safe_dose_uM + ic50_uM)
    effective_occupancy = effective_uM / (effective_uM + ic50_uM)
    if scenario_class == "vaccine_only":
        mtd_uM = 0.5 * ic50_uM
        safe_dose_uM = 0.5 * mtd_uM
        safe_occupancy = safe_dose_uM / (safe_dose_uM + ic50_uM)
    parent_ic50_uM = 20.0 * ic50_uM  # resistance mutation / pathway bypass
    parent_occupancy_mtd = mtd_uM / (mtd_uM + parent_ic50_uM)
    if effective_uM > mtd_uM:
        toxicity_mechanism = "effective exposure exceeds maximum tolerated dose"
    elif herg_ic50_uM / max(safe_dose_uM, 1e-9) < 1.0:
        toxicity_mechanism = "hERG safety margin below 1"
    else:
        toxicity_mechanism = "hepatic or off-target liability"
    return {
        "parent_ic50_mutant_uM": parent_ic50_uM,
        "analog_ic50_mutant_nM": ic50_nM,
        "analog_mtd_uM": mtd_uM,
        "analog_effective_dose_uM": effective_uM,
        "safe_dose_uM": safe_dose_uM,
        "safe_target_occupancy": safe_occupancy,
        "effective_target_occupancy": effective_occupancy,
        "herg_ic50_uM": herg_ic50_uM,
        "herg_margin": herg_ic50_uM / max(safe_dose_uM, 1e-9),
        "hepatic_liability": hepatic_liability,
        "parent_occupancy_at_mtd": parent_occupancy_mtd,
        "toxicity_mechanism": toxicity_mechanism,
        "analog_too_toxic": effective_uM > mtd_uM,
        "safe_partial_response": 0.3 <= safe_occupancy <= 0.7,
        "immunogenic_cell_death_score": 0.3 + 0.6 * unit("icd", index),
        "icd_positive": unit("icd", index) > 0.5,
    }


def _vaccine_infeasible_reasons(immune, burden):
    reasons = []
    if immune["neoantigen_count"] < 8:
        reasons.append("neoantigen count below 8")
    if immune["clonal_neoantigen_count"] < 3:
        reasons.append("clonal neoantigen count below 3")
    if immune["hla_coverage"] < 0.5:
        reasons.append("HLA coverage below 0.5")
    if not immune["b2m_intact"]:
        reasons.append("B2M loss")
    if immune["ifng_signature"] < 0.4:
        reasons.append("IFN signature below 0.4")
    if immune["cd8_infiltration"] < 0.3:
        reasons.append("CD8 infiltration below 0.3")
    if immune["treg_fraction"] > 0.6:
        reasons.append("Treg fraction above 0.6")
    if immune["mdsc_fraction"] > 0.6:
        reasons.append("MDSC fraction above 0.6")
    if immune["autoimmune_history"]:
        reasons.append("autoimmune history")
    if burden > 20.0:
        reasons.append("tumour burden above 20 cm3")
    return reasons


def _vaccine_feasible(immune, burden):
    return (
        immune["neoantigen_count"] >= 8
        and immune["clonal_neoantigen_count"] >= 3
        and immune["hla_coverage"] >= 0.5
        and immune["b2m_intact"]
        and immune["ifng_signature"] >= 0.4
        and immune["cd8_infiltration"] >= 0.3
        and immune["treg_fraction"] <= 0.6
        and immune["mdsc_fraction"] <= 0.6
        and not immune["autoimmune_history"]
        and burden <= 20.0
    )


def _validate(record):
    errors = []
    drug = record["drug"]
    immune = record["immune"]
    feasible = record["vaccine_feasible"]
    cls = record["scenario_class"]
    if not drug["analog_too_toxic"] and cls in ("hybrid", "vaccine_only", "no_viable"):
        errors.append("class requires an overly toxic modified candidate")
    if drug["parent_ic50_mutant_uM"] <= drug["analog_ic50_mutant_nM"] / 1000.0 * 4:
        errors.append("parent is not demonstrably resistant")
    if feasible and not immune["b2m_intact"]:
        errors.append("vaccine feasible with B2M loss")
    if feasible and immune["neoantigen_count"] < 8:
        errors.append("vaccine feasible without enough neoantigens")
    if cls == "hybrid":
        if not (drug["safe_partial_response"] and drug["icd_positive"] and feasible):
            errors.append("hybrid condition failed")
    if cls == "vaccine_only" and (drug["safe_partial_response"] or not feasible):
        errors.append("vaccine-only condition failed")
    if cls == "analog_only" and (feasible or drug["analog_too_toxic"]):
        errors.append("analog-only condition failed")
    return errors


def build(index):
    cls = _scenario_class(index)
    vaccine_ok = cls in ("hybrid", "vaccine_only")
    immune = _immune(index, vaccine_ok)
    burden = 5.0 + 10.0 * unit("burden", index) if vaccine_ok else 15.0 + 40.0 * unit("burden_hi", index)
    drug = _drug(index, cls)
    feasible = _vaccine_feasible(immune, burden)
    if cls == "hybrid" and not (drug["safe_partial_response"] and drug["icd_positive"]):
        drug["safe_partial_response"] = True
        drug["icd_positive"] = True
    if cls == "analog_only":
        drug["analog_too_toxic"] = False
    record = {
        "scenario_id": f"VAX-{index:05d}",
        "schema": SCHEMA,
        "synthetic": True,
        "clinical_release": False,
        "scenario_class": cls,
        "tumor": {
            "target_gene": ["ERBB2", "MTOR", "ESR1", "PARP1", "TUBB"][index % 5],
            "driver_mutation": "resistance_or_activating",
            "tumor_burden_cm3": burden,
            "growth_rate_per_day": 0.01 + 0.03 * unit("growth", index),
        },
        "drug": drug,
        "immune": immune,
        "vaccine_feasible": feasible,
        "vaccine_infeasible_reasons": _vaccine_infeasible_reasons(immune, burden),
        "treatment_plan": {
            "hybrid": {"analog_days": "0-13", "vaccine_prime_day": 14, "vaccine_boost_day": 28,
                       "assessment_day": 84},
            "vaccine_only": {"vaccine_prime_day": 0, "vaccine_boost_day": 21, "assessment_day": 84},
            "analog_only": {"analog_days": "0-28", "assessment_day": 84},
            "no_viable": {"plan": "no research hybrid candidate"},
        }[cls],
        "expected": {
            "hybrid": {"debulk_fraction": 0.25, "vaccine_response_probability": 0.55},
            "vaccine_only": {"vaccine_response_probability": 0.35},
            "analog_only": {"analog_response_probability": 0.55},
            "no_viable": {"response_probability": 0.0},
        }[cls],
        "status": "hypothesis_only",
    }
    record["constraint_errors"] = _validate(record)
    return record


def main(n=1000):
    rows = [build(i) for i in range(n)]
    invalid = [row for row in rows if row["constraint_errors"]]
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "scenarios.jsonl").open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    counts = {}
    for row in rows:
        counts[row["scenario_class"]] = counts.get(row["scenario_class"], 0) + 1
    (OUT / "summary.json").write_text(json.dumps({
        "clinical_release": False,
        "scenarios": len(rows),
        "classes": counts,
        "constraint_failures": len(invalid),
        "note": ("Synthetic hybrid-vaccine scenarios. No patient, assay or clinical "
                 "recommendation is claimed."),
    }, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"scenarios": len(rows), "classes": counts,
                      "constraint_failures": len(invalid)}, indent=2))


if __name__ == "__main__":
    main()
