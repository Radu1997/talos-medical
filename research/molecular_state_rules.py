"""Reviewed public-evidence priors for synthetic breast-cancer molecular states.

The engine writes research overlays only.  It never changes observed molecular
facts and refuses non-synthetic contexts.  Quantitative rules are executable
only when the catalog contains an explicit aggregate denominator and timing;
otherwise the rule remains a constraint or unsupported metadata entry.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
from typing import Any
from urllib.parse import urlparse


SCHEMA = "onkorag.breast_molecular_state_rules.v1"
VERSION = "breast-molecular-state-public-evidence-2026-11-07-paloma-dose1"


def _source(source_id: str, title: str, url: str, doi: str, statement: str) -> dict[str, Any]:
    return {
        "id": source_id,
        "title": title,
        "url": url,
        "doi": doi,
        "access": "public_aggregate_article",
        "evidence_statement": statement,
        "evidence_statement_sha256": hashlib.sha256(statement.encode("utf-8")).hexdigest(),
    }


def default_catalog() -> dict[str, Any]:
    """Return the reviewed catalog without any patient-derived information."""

    sources = [
        _source(
            "cristofanilli_2016_paloma3_final",
            "Fulvestrant plus palbociclib versus fulvestrant plus placebo in PALOMA-3: final analysis",
            "https://pubmed.ncbi.nlm.nih.gov/26947331/",
            "10.1016/S1470-2045(15)00613-0",
            "PALOMA-3 randomized patients to oral palbociclib 125 mg daily for 21 days followed by 7 days off in 28-day cycles plus fulvestrant 500 mg intramuscularly on days 1 and 15 of cycle 1 and day 1 of later cycles, or matching placebo plus fulvestrant.",
        ),
        _source(
            "oleary_2018_early_ctdna",
            "Early circulating tumor DNA dynamics and clonal selection with palbociclib and fulvestrant",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC5832789/",
            "10.1038/s41467-018-03215-x",
            "PALOMA-3 sampled plasma at baseline, cycle 1 day 15 and progression; PIK3CA ctDNA dynamics at day 15 were associated with outcome, while ESR1 dynamics were often subclonal.",
        ),
        _source(
            "oleary_2018_paloma3_evolution",
            "The genetic landscape and clonal evolution of breast cancer resistance to palbociclib plus fulvestrant",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC6368247/",
            "10.1158/2159-8290.CD-18-0264",
            "Paired PALOMA-3 ctDNA showed RB1 mutations emerging in 6 of 127 palbociclib-plus-fulvestrant patients and other pathway-driver evolution, generally at end of treatment.",
        ),
        _source(
            "fribbens_2018_ai_resistance",
            "Tracking evolution of aromatase inhibitor resistance with circulating tumour DNA analysis",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC6264798/",
            "10.1093/annonc/mdx483",
            "Among 39 patients progressing on first-line aromatase inhibitor therapy, 22 had ESR1 mutations at progression; detection preceded progression by a median 6.7 months, with 40.9% polyclonal among ESR1-positive cases.",
        ),
        _source(
            "kim_2018_tnbc_nac",
            "Chemoresistance Evolution in Triple-Negative Breast Cancer Delineated by Single Cell Sequencing",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC6132060/",
            "10.1016/j.cell.2018.03.041",
            "In 20 longitudinal TNBC cases receiving the study neoadjuvant regimen, 10 showed clonal extinction and 10 clonal persistence; persistent resistant genotypes were pre-existing and expression programs were reprogrammed.",
        ),
        _source(
            "schrijver_meta_receptor_discordance",
            "Receptor discordance in metastatic breast cancer: review of primary-to-metastatic alterations",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC11420314/",
            "10.1007/s10549-024-07431-6",
            "A review reports pooled primary-to-metastatic discordance estimates from meta-analysis of approximately 20% for ER, 33% for PR and 8-10% for HER2; direction and site vary.",
        ),
        _source(
            "mertins_2016_proteogenomics",
            "Proteogenomics connects somatic mutations to signalling in breast cancer",
            "https://www.nature.com/articles/nature18003",
            "10.1038/nature18003",
            "Proteomic and phosphoproteomic profiles were measured across 105 TCGA breast tumors, providing cross-sectional signalling associations but not longitudinal treatment trajectories.",
        ),
        _source(
            "yates_2015_multiregion",
            "Subclonal diversification of primary breast cancer revealed by multiregion sequencing",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC4500826/",
            "10.1038/nm.3886",
            "Multiregion primary breast-cancer sequencing demonstrated spatial subclonal diversification, supporting heterogeneity constraints but not a portable time-dependent effect size.",
        ),
        _source(
            "dawson_2013_ctdna",
            "Analysis of circulating tumor DNA to monitor metastatic breast cancer",
            "https://pubmed.ncbi.nlm.nih.gov/23484797/",
            "10.1056/NEJMoa1213261",
            "Serial ctDNA tracked disease burden in metastatic breast cancer, but assay, shedding, purity and copy number prevent treating raw VAF as a direct universal clone fraction.",
        ),
        _source(
            "razavi_2019_cfdna_sources",
            "High-intensity sequencing reveals the sources of plasma circulating cell-free DNA variants",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC7061455/",
            "10.1038/s41591-019-0652-7",
            "In 124 metastatic cancer patients with matched plasma, white-blood-cell DNA and tumor tissue, 53.2% of cfDNA mutations in cancer patients had features consistent with clonal hematopoiesis; matched cfDNA-WBC sequencing was emphasized for accurate source interpretation.",
        ),
    ]
    rules = [
        {
            "id": "paloma3_pik3ca_day15_sampling_anchor",
            "domain": "vaf_sampling",
            "data_origin": "ctdna",
            "requires_compartment_origin_gate": True,
            "source_ids": ["oleary_2018_early_ctdna"],
            "population": "advanced_hr_positive_her2_negative",
            "treatment_context": ["palbociclib", "fulvestrant"],
            "execution": {"status": "supported", "action": "sampling_anchor", "offset_days": 15},
            "effect": "Create a synthetic sampling anchor only; do not manufacture a VAF magnitude or response.",
        },
        {
            "id": "first_line_ai_esr1_detection_prior",
            "domain": "treatment_selection",
            "data_origin": "ctdna",
            "requires_compartment_origin_gate": True,
            "source_ids": ["fribbens_2018_ai_resistance"],
            "population": "advanced_hr_positive_first_line_ai_with_progression",
            "treatment_context": ["aromatase_inhibitor"],
            "execution": {
                "status": "supported",
                "action": "lead_time_binary_state",
                "event_rate": {"numerator": 22, "denominator": 39},
                "median_lead_days": 201,
                "lower_ci_lead_days": 111,
                "upper_ci_lead_days": None,
                "target": "ESR1_ctdna_detectable",
            },
            "effect": "Synthetic aggregate prior only; not an individual prediction and not proof that AI caused a mutation.",
        },
        {
            "id": "tnbc_nac_clonal_persistence_branch",
            "domain": "clonal_evolution",
            "source_ids": ["kim_2018_tnbc_nac"],
            "population": "localized_tnbc_study_regimen",
            "treatment_context": ["anthracycline", "taxane", "neoadjuvant_chemotherapy"],
            "execution": {
                "status": "supported",
                "action": "binary_branch_at_event",
                "event_rate": {"numerator": 10, "denominator": 20},
                "event": "treatment_completion_day",
                "positive_state": "clonal_persistence",
                "negative_state": "clonal_extinction",
            },
            "effect": "Study-regimen synthetic branch; no gene-specific VAF or new mutation is generated.",
        },
        {
            "id": "paloma3_rb1_end_treatment_prior",
            "domain": "treatment_selection",
            "data_origin": "ctdna",
            "requires_compartment_origin_gate": True,
            "source_ids": ["oleary_2018_paloma3_evolution", "cristofanilli_2016_paloma3_final"],
            "population": "advanced_hr_positive_her2_negative",
            "treatment_context": ["palbociclib", "fulvestrant"],
            "execution": {
                "status": "supported",
                "action": "binary_branch_at_event",
                "event_rate": {"numerator": 6, "denominator": 127},
                "event": "end_of_treatment_day",
                "positive_state": "RB1_resistance_signal",
                "negative_state": "no_RB1_signal_generated",
            },
            "effect": "Aggregate research prior; no exact RB1 variant or protein sequence is created.",
            "directional_evidence": {
                "endpoint": "newly_detectable_RB1_mutation_at_end_of_treatment",
                "palbociclib_plus_fulvestrant": {"numerator": 6, "denominator": 127},
                "placebo_plus_fulvestrant": {"numerator": 0, "denominator": 68},
                "interpretation": "Randomized-arm association consistent with treatment selection in a minority; not patient-level causality and not a universal acquired-mutation effect.",
            },
        },
        *[
            {
                "id": f"metastatic_{receptor.lower()}_discordance_prior",
                "domain": "expression_abundance",
                "source_ids": ["schrijver_meta_receptor_discordance"],
                "population": "paired_primary_metastatic_breast_cancer",
                "treatment_context": [],
                "execution": {
                    "status": "supported",
                    "action": "binary_branch_at_event",
                    "event_rate": {"numerator": numerator, "denominator": 100},
                    "event": "metastatic_progression_day",
                    "positive_state": f"{receptor}_status_discordant",
                    "negative_state": f"{receptor}_status_unchanged_in_synthetic_overlay",
                },
                "effect": "Status-discordance prior only; direction and continuous abundance are not inferred.",
            }
            for receptor, numerator in (("ER", 20), ("PR", 33), ("HER2", 8))
        ],
        {
            "id": "vaf_requires_measurement_context",
            "domain": "vaf_trajectory",
            "source_ids": ["dawson_2013_ctdna", "oleary_2018_early_ctdna"],
            "population": "all",
            "treatment_context": [],
            "execution": {"status": "constraint_only", "action": "none"},
            "effect": "Never convert VAF directly to clone fraction or invent a numeric trajectory without assay, purity, copy-number, shedding and detection-limit context.",
        },
        {
            "id": "cfdna_tumor_origin_requires_compartment_controls",
            "domain": "vaf_trajectory",
            "source_ids": ["razavi_2019_cfdna_sources", "fribbens_2018_ai_resistance"],
            "population": "all",
            "treatment_context": [],
            "execution": {"status": "constraint_only", "action": "none"},
            "effect": "A plasma/cfDNA variant cannot enter a tumor VAF or clonal-selection trajectory unless exact identity is supported in matched tumor and excluded in contemporaneous matched white-blood-cell sequencing; otherwise its compartment of origin remains unresolved.",
        },
        {
            "id": "tnbc_expression_reprogramming_no_effect_size",
            "domain": "expression_abundance",
            "source_ids": ["kim_2018_tnbc_nac"],
            "population": "localized_tnbc_study_regimen",
            "treatment_context": ["anthracycline", "taxane", "neoadjuvant_chemotherapy"],
            "execution": {"status": "constraint_only", "action": "none"},
            "effect": "Expression reprogramming is supported qualitatively, but no portable gene-wise magnitude or ten-point time curve is available.",
        },
        {
            "id": "phosphoproteome_longitudinal_effect_unavailable",
            "domain": "post_translational_state",
            "source_ids": ["mertins_2016_proteogenomics"],
            "population": "breast_cancer_cross_sectional",
            "treatment_context": [],
            "execution": {"status": "unsupported", "action": "none"},
            "effect": "Cross-sectional phosphoproteomics cannot define treatment-timed phosphorylation trajectories; leave PTM states unavailable unless measured.",
        },
        {
            "id": "spatial_subclones_not_time_series",
            "domain": "clonal_evolution",
            "source_ids": ["yates_2015_multiregion"],
            "population": "primary_breast_cancer",
            "treatment_context": [],
            "execution": {"status": "constraint_only", "action": "none"},
            "effect": "Spatial subclonal diversity constrains interpretation but supplies no universal temporal growth rate.",
        },
    ]
    protocol_dose_references = [
        {
            "id": "paloma3_palbociclib_fulvestrant_protocol",
            "source_ids": ["cristofanilli_2016_paloma3_final"],
            "population": "advanced_hr_positive_her2_negative_after_endocrine_progression",
            "representation_kind": "literature_protocol_reference",
            "administered_to_synthetic_case": False,
            "exposure_verified": False,
            "dose_adjustments_simulated": False,
            "pharmacokinetics_inferred": False,
            "components": [
                {
                    "drug": "palbociclib", "amount": 125, "unit": "mg", "route": "oral",
                    "frequency": "once_daily", "days_on": 21, "days_off": 7, "cycle_days": 28,
                },
                {
                    "drug": "fulvestrant", "amount": 500, "unit": "mg", "route": "intramuscular",
                    "cycle_1_days": [1, 15], "later_cycle_days": [1], "cycle_days": 28,
                },
            ],
            "limitations": [
                "Protocol dose is not evidence that any synthetic case received a drug.",
                "No adherence, dose reduction, interruption, exposure, concentration, AUC, or pharmacokinetic effect is inferred.",
                "Careplan proposal timestamps do not establish treatment administration timestamps.",
            ],
        }
    ]
    toy_defaults = {
        "treatment_timing": {
            "evidence_kind": "explicit_toy_assumption",
            "literature_backed": False,
            "default_administration_indices": [],
            "requires_explicit_event_days": True,
            "careplan_indices_are_not_administration": [3, 7],
            "reason": "The ten-point synthetic timeline has careplan proposals at indices 3 and 7, but proposals do not prove drug administration.",
        }
    }
    catalog = {
        "schema": SCHEMA,
        "version": VERSION,
        "reviewed_at": "2026-11-06",
        "population_scope": "public aggregate breast-cancer research",
        "sources": sources,
        "rules": rules,
        "protocol_dose_references": protocol_dose_references,
        "toy_defaults": toy_defaults,
        "global_constraints": [
            "Outputs are explicitly synthetic research overlays and never observed patient facts.",
            "No rule creates genomic coordinates, nucleotide sequences, protein sequences, exact variants, drug efficacy or clinical recommendations.",
            "Unsupported and constraint-only rules cannot mutate a state timeline.",
            "A missing treatment, subtype or event requirement fails closed.",
            "Literature protocol doses are references only and cannot be relabeled as administered exposure.",
        ],
    }
    validate_catalog(catalog)
    return catalog


def _positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def validate_catalog(catalog: dict[str, Any]) -> None:
    if not isinstance(catalog, dict) or catalog.get("schema") != SCHEMA:
        raise ValueError("unsupported molecular-state rule catalog")
    if catalog.get("version") != VERSION:
        raise ValueError("catalog version mismatch")
    sources = catalog.get("sources")
    rules = catalog.get("rules")
    if not isinstance(sources, list) or not sources or not isinstance(rules, list) or not rules:
        raise ValueError("catalog requires sources and rules")
    source_ids: set[str] = set()
    for source in sources:
        if not isinstance(source, dict) or not isinstance(source.get("id"), str):
            raise ValueError("invalid source")
        if source["id"] in source_ids:
            raise ValueError("duplicate source id")
        source_ids.add(source["id"])
        parsed = urlparse(source.get("url", ""))
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("source URL must be public HTTPS")
        statement = source.get("evidence_statement")
        if not isinstance(statement, str) or not statement:
            raise ValueError("source evidence statement missing")
        if source.get("evidence_statement_sha256") != hashlib.sha256(statement.encode("utf-8")).hexdigest():
            raise ValueError("source evidence statement hash mismatch")
    rule_ids: set[str] = set()
    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(rule.get("id"), str) or rule["id"] in rule_ids:
            raise ValueError("invalid or duplicate rule")
        rule_ids.add(rule["id"])
        if not set(rule.get("source_ids", [])) <= source_ids:
            raise ValueError("rule references unknown source")
        execution = rule.get("execution")
        if not isinstance(execution, dict) or execution.get("status") not in {"supported", "constraint_only", "unsupported"}:
            raise ValueError("invalid rule execution status")
        if execution["status"] == "supported" and execution.get("action") in {"binary_branch_at_event", "lead_time_binary_state"}:
            rate = execution.get("event_rate")
            if not isinstance(rate, dict) or not _positive_int(rate.get("numerator")) or not _positive_int(rate.get("denominator")):
                raise ValueError("executable probability requires aggregate counts")
            if rate["numerator"] > rate["denominator"]:
                raise ValueError("aggregate probability exceeds one")
        if execution["status"] == "supported" and rule.get("data_origin") == "ctdna":
            if rule.get("requires_compartment_origin_gate") is not True:
                raise ValueError("executable ctDNA rules require the compartment-origin gate")
        if rule.get("requires_compartment_origin_gate") is True and rule.get("data_origin") != "ctdna":
            raise ValueError("the compartment-origin gate is only defined for ctDNA rules")
    references = catalog.get("protocol_dose_references")
    if not isinstance(references, list) or not references:
        raise ValueError("catalog requires protocol dose references")
    reference_ids: set[str] = set()
    for reference in references:
        if not isinstance(reference, dict) or not isinstance(reference.get("id"), str):
            raise ValueError("invalid protocol dose reference")
        if reference["id"] in reference_ids:
            raise ValueError("duplicate protocol dose reference")
        reference_ids.add(reference["id"])
        if reference.get("representation_kind") != "literature_protocol_reference":
            raise ValueError("protocol dose must remain a literature reference")
        if reference.get("administered_to_synthetic_case") is not False or reference.get("exposure_verified") is not False:
            raise ValueError("protocol dose cannot assert administration or exposure")
        if reference.get("pharmacokinetics_inferred") is not False:
            raise ValueError("protocol dose cannot infer pharmacokinetics")
        if not set(reference.get("source_ids", [])) <= source_ids:
            raise ValueError("protocol dose references unknown source")
        components = reference.get("components")
        if not isinstance(components, list) or not components:
            raise ValueError("protocol dose requires components")
        for component in components:
            if (not isinstance(component, dict) or not isinstance(component.get("drug"), str)
                    or isinstance(component.get("amount"), bool)
                    or not isinstance(component.get("amount"), (int, float))
                    or component["amount"] <= 0
                    or component.get("unit") != "mg"
                    or component.get("route") not in {"oral", "intramuscular"}):
                raise ValueError("invalid protocol dose component")
    timing = catalog.get("toy_defaults", {}).get("treatment_timing")
    if (not isinstance(timing, dict) or timing.get("evidence_kind") != "explicit_toy_assumption"
            or timing.get("literature_backed") is not False
            or timing.get("default_administration_indices") != []
            or timing.get("requires_explicit_event_days") is not True):
        raise ValueError("toy timing defaults must fail closed")


def build_protocol_dose_reference(
    reference_id: str,
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a provenance-linked protocol schedule without asserting administration."""

    selected_catalog = copy.deepcopy(catalog if catalog is not None else default_catalog())
    validate_catalog(selected_catalog)
    matches = [row for row in selected_catalog["protocol_dose_references"] if row["id"] == reference_id]
    if len(matches) != 1:
        raise ValueError("unknown protocol dose reference")
    reference = matches[0]
    return {
        "schema": "onkorag.literature_protocol_dose_reference.v1",
        "catalog_version": selected_catalog["version"],
        "catalog_sha256": catalog_sha256(selected_catalog),
        **reference,
        "synthetic": True,
        "observed": False,
        "patient_specific": False,
        "administration_status": "not_established",
    }


def catalog_sha256(catalog: dict[str, Any]) -> str:
    validate_catalog(catalog)
    hashed = {key: value for key, value in catalog.items() if key != "catalog_sha256"}
    raw = json.dumps(hashed, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def screen_ctdna_variant_origin(evidence: dict[str, Any]) -> dict[str, Any]:
    """Fail closed unless a cfDNA signal is separated from blood-cell clones.

    The input deliberately contains only compartment-control booleans.  Patient
    identifiers, genomic coordinates, alleles and sequences are rejected.
    """

    if not isinstance(evidence, dict):
        raise ValueError("evidence must be a dictionary")
    allowed = {"source_material", "plasma_variant_detected", "matched_wbc", "matched_tumor"}
    if set(evidence) - allowed:
        raise ValueError("unsupported or identifying evidence fields")
    if evidence.get("source_material") not in {"plasma_cfdna", "plasma_ctdna"}:
        return {
            "status": "not_applicable",
            "tumor_trajectory_eligible": False,
            "reason": "source_material_is_not_plasma_cfdna",
        }
    if evidence.get("plasma_variant_detected") is not True:
        return {
            "status": "origin_unresolved",
            "tumor_trajectory_eligible": False,
            "reason": "plasma_signal_not_explicitly_detected",
        }
    wbc = evidence.get("matched_wbc")
    tumor = evidence.get("matched_tumor")
    if not isinstance(wbc, dict) or set(wbc) != {"tested", "contemporaneous", "variant_detected"}:
        return {
            "status": "origin_unresolved",
            "tumor_trajectory_eligible": False,
            "reason": "matched_wbc_control_incomplete",
        }
    if not isinstance(tumor, dict) or set(tumor) != {"tested", "identity_exact", "variant_detected"}:
        return {
            "status": "origin_unresolved",
            "tumor_trajectory_eligible": False,
            "reason": "matched_tumor_control_incomplete",
        }
    if wbc.get("tested") is not True or wbc.get("contemporaneous") is not True:
        return {
            "status": "origin_unresolved",
            "tumor_trajectory_eligible": False,
            "reason": "matched_wbc_control_incomplete",
        }
    if wbc.get("variant_detected") is not False:
        return {
            "status": "origin_unresolved",
            "tumor_trajectory_eligible": False,
            "reason": "hematopoietic_origin_not_excluded",
        }
    if (tumor.get("tested") is not True or tumor.get("identity_exact") is not True
            or tumor.get("variant_detected") is not True):
        return {
            "status": "origin_unresolved",
            "tumor_trajectory_eligible": False,
            "reason": "matched_tumor_identity_not_established",
        }
    return {
        "status": "tumor_origin_supported",
        "tumor_trajectory_eligible": True,
        "reason": "exact_matched_tumor_identity_with_contemporaneous_wbc_exclusion",
        "interpretation": (
            "Compartment controls support tumor origin for research trajectory use; "
            "they do not establish clonality, treatment causality, or clinical significance."
        ),
    }


def _draw(seed_key: str, rule_id: str) -> float:
    raw = hashlib.sha256((VERSION + "|" + seed_key + "|" + rule_id).encode("utf-8")).digest()
    return int.from_bytes(raw[:8], "big") / float(1 << 64)


def _closest_index(timeline: list[dict[str, Any]], target_day: int) -> int:
    return min(range(len(timeline)), key=lambda index: (abs(timeline[index]["day"] - target_day), index))


def _matches(rule: dict[str, Any], context: dict[str, Any]) -> bool:
    population = rule["population"]
    if population != "all" and context.get("population") != population:
        return False
    treatments = context.get("treatments")
    if not isinstance(treatments, list) or any(not isinstance(value, str) for value in treatments):
        return False
    return set(rule.get("treatment_context", [])) <= set(treatments)


def build_molecular_state_overlay(
    timeline: list[dict[str, Any]],
    context: dict[str, Any],
    catalog: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a deterministic ten-point aggregate-informed synthetic overlay."""

    selected_catalog = copy.deepcopy(catalog if catalog is not None else default_catalog())
    validate_catalog(selected_catalog)
    if not isinstance(context, dict) or context.get("synthetic") is not True:
        raise ValueError("molecular-state overlays require an explicitly synthetic context")
    seed_key = context.get("seed_key")
    if not isinstance(seed_key, str) or not seed_key or seed_key != seed_key.strip():
        raise ValueError("synthetic context requires a stable nonempty seed_key")
    if not isinstance(timeline, list) or len(timeline) != 10:
        raise ValueError("timeline must contain exactly ten timestamps")
    days: list[int] = []
    for expected_index, row in enumerate(timeline):
        if not isinstance(row, dict) or row.get("index") != expected_index:
            raise ValueError("timeline indices must be exactly zero through nine")
        day = row.get("day")
        if isinstance(day, bool) or not isinstance(day, int) or day < 0:
            raise ValueError("timeline days must be nonnegative integers")
        days.append(day)
    if days != sorted(days) or len(set(days)) != len(days):
        raise ValueError("timeline days must be strictly increasing")

    states = [{"index": row["index"], "day": row["day"], "synthetic_molecular_events": []} for row in timeline]
    audit: list[dict[str, Any]] = []
    event_days = context.get("event_days", {})
    if not isinstance(event_days, dict):
        raise ValueError("event_days must be a dictionary")
    treatment_start = event_days.get("treatment_start_day")

    for rule in selected_catalog["rules"]:
        execution = rule["execution"]
        if execution["status"] != "supported":
            audit.append({"rule_id": rule["id"], "status": execution["status"], "applied": False})
            continue
        if not _matches(rule, context):
            audit.append({"rule_id": rule["id"], "status": "context_not_matched", "applied": False})
            continue
        if rule.get("requires_compartment_origin_gate") is True:
            origin_evidence = context.get("ctdna_origin_evidence")
            if not isinstance(origin_evidence, dict):
                origin_evidence = {}
            origin = screen_ctdna_variant_origin(origin_evidence)
            if origin.get("tumor_trajectory_eligible") is not True:
                audit.append({
                    "rule_id": rule["id"],
                    "status": "ctdna_origin_unresolved",
                    "applied": False,
                    "reason": origin.get("reason", "ctdna_origin_unresolved"),
                })
                continue
        action = execution["action"]
        if action == "sampling_anchor":
            if isinstance(treatment_start, bool) or not isinstance(treatment_start, int) or treatment_start < 0:
                audit.append({"rule_id": rule["id"], "status": "required_event_missing", "applied": False})
                continue
            target = treatment_start + execution["offset_days"]
            index = _closest_index(timeline, target)
            states[index]["synthetic_molecular_events"].append({
                "rule_id": rule["id"], "kind": "sampling_anchor", "target_day": target,
                "value_generated": False,
            })
            audit.append({"rule_id": rule["id"], "status": "applied", "applied": True, "index": index})
            continue
        rate = execution["event_rate"]
        probability = rate["numerator"] / rate["denominator"]
        selected = _draw(seed_key, rule["id"]) < probability
        if action == "binary_branch_at_event":
            event_day = event_days.get(execution["event"])
            if isinstance(event_day, bool) or not isinstance(event_day, int) or event_day < 0:
                audit.append({"rule_id": rule["id"], "status": "required_event_missing", "applied": False})
                continue
            index = _closest_index(timeline, event_day)
            state = execution["positive_state"] if selected else execution["negative_state"]
            states[index]["synthetic_molecular_events"].append({
                "rule_id": rule["id"], "kind": "aggregate_binary_prior", "state": state,
                "aggregate_counts": copy.deepcopy(rate), "value_generated": False,
            })
            audit.append({"rule_id": rule["id"], "status": "applied", "applied": True, "index": index})
            continue
        if action == "lead_time_binary_state":
            progression = event_days.get("progression_day")
            if isinstance(progression, bool) or not isinstance(progression, int) or progression < 0:
                audit.append({"rule_id": rule["id"], "status": "required_event_missing", "applied": False})
                continue
            if not selected:
                audit.append({"rule_id": rule["id"], "status": "aggregate_branch_not_selected", "applied": False})
                continue
            target = max(0, progression - execution["median_lead_days"])
            index = _closest_index(timeline, target)
            states[index]["synthetic_molecular_events"].append({
                "rule_id": rule["id"], "kind": "aggregate_lead_time_prior",
                "state": execution["target"], "target_day": target,
                "aggregate_counts": copy.deepcopy(rate), "value_generated": False,
                "timing_limitation": "median lead time; upper confidence bound unavailable",
            })
            audit.append({"rule_id": rule["id"], "status": "applied", "applied": True, "index": index})
            continue
        raise ValueError("unsupported executable action")

    for state in states:
        state["synthetic_molecular_events"].sort(key=lambda event: event["rule_id"])
    if any(not math.isfinite(_draw(seed_key, rule["id"])) for rule in selected_catalog["rules"]):
        raise ValueError("deterministic draw failure")
    return {
        "schema": "onkorag.synthetic_molecular_state_overlay.v1",
        "catalog_version": selected_catalog["version"],
        "catalog_sha256": catalog_sha256(selected_catalog),
        "synthetic": True,
        "observed": False,
        "patient_specific": False,
        "states": states,
        "audit": audit,
        "interpretation": (
            "Aggregate-informed synthetic research overlay only. Events are not measured patient facts, "
            "causal effects, clinical predictions, or evidence of treatment efficacy."
        ),
    }
