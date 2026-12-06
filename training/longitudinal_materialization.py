"""Build reviewed aggregate longitudinal rules and a separate synthetic cohort."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import re
import sqlite3

from onkorag.data.longitudinal_synthesis import generate_longitudinal
from onkorag.training.clinical_decision_enrichment import (
    enrich_clinical_decision_layer,
    validate_clinical_decision_layer,
)


MIMIC_URL = "https://physionet.org/content/mimic-iv-demo/2.2/"
GDC_URL = "https://docs.gdc.cancer.gov/Data_Portal/Users_Guide/clinical_data_analysis/"
GENIE_URL = "https://aacrprojectgenie.org/data/"
SYNTHEA_URL = "https://github.com/synthetichealth/synthea"
SOURCE_REFS = [MIMIC_URL, GDC_URL, GENIE_URL, SYNTHEA_URL]
FOLD_MODEL_VERSION = "boltz-2.2.1"
FHIR_PROVENANCE = "urn:onkorag:provenance"
DIRECT_CATEGORIES = {
    "Chemistry",
    "Labs",
    "Hematology",
    "Routine Vital Signs",
    "Blood Gas",
    "Hemodynamics",
    "General",
    "GI/GU",
    "Pain/Sedation",
    "Skin - Impairment",
}
EXCLUDED_CATEGORIES = {
    "Alarms",
    "Treatments",
    "Dialysis",
    "Cardiovascular (Pacer Data)",
    "IABP",
    "PiCCO",
    "NICOM",
}
EXCLUDED_LABEL = re.compile(
    r"\b(alarm|setting|set point|threshold|ventilator|pacer|iabp|picco|nicom|dialysis|dose|infusion)\b",
    re.IGNORECASE,
)


def _slug(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")
    return text or "observation"


def _finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and value == value
        and abs(value) < 1e9
    )


def _classify(item):
    if item.get("supported") is not True:
        return False, list(item.get("unsupported_reasons") or ["source_support_gate_failed"])
    category = item.get("category")
    label = item.get("label", "")
    if category in EXCLUDED_CATEGORIES:
        return False, ["not_direct_patient_measurement_category"]
    if EXCLUDED_LABEL.search(label):
        return False, ["not_direct_patient_measurement_label"]
    if category == "Respiratory" and not item.get("normalized"):
        return False, ["respiratory_device_semantics_not_normalized"]
    if category not in DIRECT_CATEGORIES and not item.get("normalized"):
        return False, ["patient_measurement_semantics_not_reviewed"]
    distribution = item.get("robust_distribution") or {}
    lo, hi, median = distribution.get("q01"), distribution.get("q99"), distribution.get("median")
    if not all(_finite_number(value) for value in (lo, hi, median)) or not lo < hi or not lo <= median <= hi:
        return False, ["robust_bounds_unavailable"]
    unit = item.get("normalized_unit")
    if not isinstance(unit, str) or not unit.strip():
        return False, ["normalized_unit_missing"]
    observations = item.get("observations")
    if isinstance(observations, bool) or not isinstance(observations, int) or observations < 30:
        return False, ["insufficient_numeric_support"]
    return True, []


def _correlation_loadings(summary):
    totals = {}
    counts = {}
    for pair, row in (summary.get("same_subject_day_correlations") or {}).items():
        if not isinstance(row, dict) or row.get("paired_subject_days", 0) < 30:
            continue
        value = row.get("pearson")
        if not _finite_number(value):
            continue
        names = pair.split("__")
        if len(names) != 2:
            continue
        for name in names:
            totals[name] = totals.get(name, 0.0) + float(value)
            counts[name] = counts.get(name, 0) + 1
    return {name: max(-0.75, min(0.75, totals[name] / counts[name])) for name in totals}


def build_rule_artifacts(summary, source_manifest):
    items = list((summary.get("observation_catalog") or {}).get("items") or [])
    if not items:
        raise ValueError("public observation catalog missing")
    loadings = _correlation_loadings(summary)
    selected = {}
    excluded = []
    for item in items:
        ok, reasons = _classify(item)
        normalized = item.get("normalized") or {}
        system = "http://loinc.org" if normalized.get("loinc") else item.get("source_system")
        code = normalized.get("loinc") or str(item.get("source_code", ""))
        unit = normalized.get("ucum") or item.get("normalized_unit")
        identity = (system, code, unit)
        if not ok or not all(isinstance(value, str) and value.strip() for value in identity):
            excluded.append(
                {
                    "label": item.get("label"),
                    "source_code": str(item.get("source_code", "")),
                    "reasons": reasons or ["stable_identity_missing"],
                }
            )
            continue
        prior = selected.get(identity)
        if prior is None or item["observations"] > prior["observations"]:
            if prior is not None:
                excluded.append(
                    {
                        "label": prior.get("label"),
                        "source_code": str(prior.get("source_code", "")),
                        "reasons": ["duplicate_stable_identity_lower_support"],
                    }
                )
            selected[identity] = item
        else:
            excluded.append(
                {
                    "label": item.get("label"),
                    "source_code": str(item.get("source_code", "")),
                    "reasons": ["duplicate_stable_identity_lower_support"],
                }
            )
    if not selected:
        raise ValueError("no reviewed patient measurements")

    research_catalog = []
    biomarkers = []
    for index, ((system, code, unit), item) in enumerate(selected.items()):
        distribution = item["robust_distribution"]
        normalized = item.get("normalized") or {}
        concept = normalized.get("concept")
        source_id = item.get("source_table", "source") + ":" + str(item.get("source_code"))
        rule_id = (
            "mimic-iv-demo-2.2:"
            + hashlib.sha256((system + "|" + code + "|" + unit).encode()).hexdigest()[:16]
        )
        provenance = "MIMIC-IV Demo v2.2 aggregate; direct patient measurement; descriptive, ICU-biased"
        research_catalog.append(
            {
                "system": system,
                "code": code,
                "display": item["label"],
                "unit": unit,
                "unit_code": unit,
                "lower": distribution["q01"],
                "upper": distribution["q99"],
                "rule_id": rule_id,
                "sample_size": item["observations"],
                "support_status": "supported",
                "provenance": provenance,
                "source_refs": [MIMIC_URL],
                "patient_fact": False,
                "synthetic_only": True,
            }
        )
        loading = loadings.get(concept, 0.0) if concept else 0.0
        q05, q95 = distribution.get("q05"), distribution.get("q95")
        noise = (
            (float(q95) - float(q05)) / 3.29
            if _finite_number(q05) and _finite_number(q95) and q95 > q05
            else (distribution["q99"] - distribution["q01"]) / 10
        )
        biomarkers.append(
            {
                "name": _slug(
                    (concept or item["source_table"] + "_" + str(item["source_code"])) + "_" + str(index)
                ),
                "display": item["label"],
                "system": system,
                "code": code,
                "unit": unit,
                "unit_code": unit,
                "category": "laboratory" if item.get("source_table") == "labevents" else "vital-signs",
                "source_id": source_id,
                "source_url": MIMIC_URL,
                "sample_size": item["observations"],
                "supported": True,
                "code_stable": True,
                "unit_stable": True,
                "robust_bounds": True,
                "minimum": distribution["q01"],
                "maximum": distribution["q99"],
                "baseline": distribution["median"],
                "missing_probability": min(
                    1.0, max(0.0, float(item.get("source_subject_missing_fraction") or 0))
                ),
                "drift_per_step": 0.0,
                "progression_coefficient": 0.0,
                "recovery_rate": 0.15,
                "noise_sd": max(0.0, noise / 4),
                "careplan_effects": {"3": 0.0, "7": 0.0},
                "covariance_supported": bool(concept and concept in loadings),
                "correlation_loading": loading if concept and concept in loadings else 0.0,
                "covariance_group": "mimic-demo-same-day" if concept and concept in loadings else None,
                "decimals": 2,
            }
        )

    research_payload = {
        "population": "breast",
        "provenance": "supervisor-reviewed public aggregate catalog",
        "source_kind": "public_corpus_aggregate",
        "reviewed": True,
        "patient_fact": False,
        "fetch_during_patient_processing": False,
        "timestamp_count": 10,
        "careplan_indices": [3, 7],
        "source_refs": SOURCE_REFS,
        "observation_catalog": research_catalog,
        "drug_effects": {
            "status": "quantitative_effects_unavailable",
            "policy": "zero_effect_unless_source_supported",
            "causal_claim": False,
        },
        "progression_effects": {
            "status": "event_timing_only",
            "policy": "synthetic_monotone_scenario",
            "causal_claim": False,
        },
    }
    generator_rules = {
        "reviewed": True,
        "id": "mimic-demo-longitudinal-observations-v1",
        "version": "1",
        "source_name": "MIMIC-IV Demo v2.2 aggregate with synthetic oncology event scaffold",
        "source_url": MIMIC_URL,
        "retrieved_at": source_manifest["retrieved_at"],
        "minimum_sample_size": 30,
        "progression_curve": [0.0, 0.04, 0.08, 0.14, 0.21, 0.29, 0.38, 0.48, 0.59, 0.71],
        "biomarkers": biomarkers,
        "effect_policy": {
            "drug_effects": "zero_quantitative_effect_unavailable",
            "progression_effects": "zero_quantitative_effect_unavailable",
            "causal_claim": False,
        },
        "molecular_state_policy": {
            "reviewed": True,
            "id": "reviewed-local-molecular-state-v1",
            "recorded_variant_tag": "synthetic-variant-reference-context",
            "synthetic_variant_tag": "evidence-grounded-synthetic-assignment",
            "temporal_vaf_factors": [0.90, 0.94, 0.98, 1.00, 1.04, 1.08, 1.12, 1.16, 1.20, 1.24],
            "synthetic_acquisition_index": 4,
            "synthetic_loss_index": 9,
            "selection_event_index": 5,
            "clone_fraction_policy": "unavailable_without_reviewed_purity_copy_number_and_zygosity",
            "protein_abundance_policy": "carry_source_value_as_non_observed_temporal_context",
            "gene_expression_policy": "unavailable_without_reviewed_measurement",
            "careplan_is_treatment_administration": False,
            "causal_claim": False,
        },
        "synthetic_study_policy": {
            "reviewed": True,
            "id": "synthetic-study-overlay-v1",
            "version": "1",
            "arms": ["proposal_sequence_a", "proposal_sequence_b", "observation_only"],
            "careplan_indices": [3, 7],
            "clinical_administration_inferred": False,
            "clinical_dosing_advice": False,
            "causal_claim": False,
            "assumption_flags": [
                "toy_nonrandomized_assignment",
                "synthetic_exposure_only",
                "synthetic_outcomes_only",
                "protocol_reference_dose_not_individualized",
                "missingness_is_simulated",
                "pfs_os_are_toy_endpoints",
                "no_clinical_recommendation",
            ],
        },
        "clinical_decision_policy": {
            "reviewed": True,
            "id": "synthetic-clinical-decision-layer-v1",
            "version": "1",
            "synthetic_only": True,
            "patient_facts_modified": False,
            "clinical_ground_truth": False,
            "domains": [
                "pathology",
                "staging",
                "serial_imaging",
                "treatment_exposure",
                "toxicity",
                "procedures",
                "patient_reported_outcomes",
                "decision_rationale",
                "preferences",
                "contraindication_review",
            ],
        },
        "source_refs": SOURCE_REFS,
    }
    report = {
        "source_catalog_items": len(items),
        "included_measurements": len(biomarkers),
        "excluded_items": len(excluded),
        "exclusion_reasons": {},
        "raw_source_identifiers_retained": False,
    }
    for row in excluded:
        for reason in row["reasons"]:
            report["exclusion_reasons"][reason] = report["exclusion_reasons"].get(reason, 0) + 1
    return research_payload, generator_rules, report


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _completed_fold_models(root: Path):
    """Return sequence-free metadata for locally verified completed artifacts."""
    models = {}
    for result_path in sorted((root / "data/mutant-fold-jobs").glob("*/result.json")):
        artifact = _read_json(result_path)
        if artifact.get("status") != "completed":
            continue
        job_id = result_path.parent.name
        input_payload = _read_json(result_path.parent / "input.json")
        sequences = input_payload.get("sequences")
        if not isinstance(sequences, list) or len(sequences) != 1:
            raise ValueError("completed fold input must contain exactly one sequence")
        sequence = (sequences[0].get("protein") or {}).get("sequence")
        if not isinstance(sequence, str) or not sequence:
            raise ValueError("completed fold sequence missing")
        digest = hashlib.sha256(sequence.encode("ascii")).hexdigest()
        provenance = artifact.get("provenance") or {}
        mutation = artifact.get("mutation") or {}
        residue = mutation.get("residue")
        backbone = artifact.get("backbone")
        if (
            artifact.get("job_id") != job_id
            or provenance.get("mutant_sequence_sha256") != digest
            or isinstance(residue, bool)
            or not isinstance(residue, int)
            or not 1 <= residue <= len(sequence)
            or sequence[residue - 1] != mutation.get("alternate")
            or not isinstance(backbone, list)
            or len(backbone) != len(sequence)
        ):
            raise ValueError("completed fold identity mismatch")
        models[job_id] = {
            "job_id": job_id,
            "sequence_sha256": digest,
            "gene": provenance.get("gene"),
            "mutation": mutation.get("label"),
            "model_version": artifact.get("model_version", FOLD_MODEL_VERSION),
            "structure_kind": artifact.get("structure_kind", "single_variant_mutant_prediction"),
            "patient_specific": False,
            "complete_patient_haplotype": False,
            "sequence_included": False,
            "artifact": str(result_path.relative_to(root).as_posix()),
        }
    if not models:
        raise ValueError("no verified completed fold artifact available")
    return models


def _case_fold_links(root: Path, model_ids):
    links = {}
    database = root / "data/development-agent/specialists.sqlite"
    if not database.is_file():
        return links
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True) as db:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='cohort_fold_results'"
        ).fetchone():
            return links
        for case_id, body in db.execute("SELECT case_id,result FROM cohort_fold_results"):
            try:
                value = json.loads(body)
            except (TypeError, ValueError):
                continue
            jobs = sorted(
                {
                    row.get("job_id")
                    for row in value.get("variants", [])
                    if isinstance(row, dict)
                    and row.get("status") == "completed"
                    and row.get("job_id") in model_ids
                }
            )
            if jobs:
                links[case_id] = jobs
    return links


def attach_fold_eligibility(timeline, job_ids, models, synthetic_scenario_job_id):
    """Attach one sequence-free, non-observed eligibility record per timepoint."""
    if not isinstance(timeline, list) or [row.get("index") for row in timeline] != list(range(10)):
        raise ValueError("timeline must contain indices 0 through 9")
    verified = bool(job_ids)
    selected = list(job_ids) if verified else [synthetic_scenario_job_id]
    if not selected or any(job_id not in models for job_id in selected):
        raise ValueError("fold eligibility references an unverified model")
    mapping_kind = "verified_patient_mapping" if verified else "synthetic_altered_mapping"
    basis = "verified_mapping_carried_forward" if verified else "synthetic_altered_comparison"
    for row in timeline:
        row["fold_eligibility"] = {
            "status": "eligible_completed_artifact",
            "eligible": True,
            "mapping_kind": mapping_kind,
            "basis": basis,
            "synthetic": not verified,
            "observed_at_timestamp": False,
            "patient_specific": False,
            "complete_patient_haplotype": False,
            "phase_status": "unknown_not_selected",
            "job_ids": selected,
            "model_versions": sorted({models[job_id]["model_version"] for job_id in selected}),
            "sequence_included": False,
            "submission_required": False,
            "interpretation": (
                "Existing verified canonical-background mapping carried forward for a synthetic timepoint; "
                "not an observation at this timestamp."
                if verified
                else "Explicitly synthetic altered-protein comparison mapping; not patient evidence or an observed sequence."
            ),
        }
    return timeline


def _extension_value(resource, url):
    for extension in resource.get("extension", []):
        if extension.get("url") != url:
            continue
        for key, value in extension.items():
            if key.startswith("value"):
                return value
    return None


def _source_variants(bundle):
    variants = []
    seen = set()
    for entry in bundle.get("entry", []):
        resource = entry.get("resource", {})
        if resource.get("resourceType") != "MolecularSequence":
            continue
        gene = _extension_value(resource, "urn:onkorag:gene")
        row = (resource.get("variant") or [{}])[0]
        chromosome = ((resource.get("referenceSeq") or {}).get("chromosome") or {}).get("text")
        start, reference, alternate = row.get("start"), row.get("referenceAllele"), row.get("observedAllele")
        if (
            not isinstance(gene, str)
            or not gene.strip()
            or isinstance(start, bool)
            or not isinstance(start, int)
        ):
            continue
        if not isinstance(reference, str) or not isinstance(alternate, str) or reference == alternate:
            continue
        identity = (gene, chromosome, start, reference, alternate)
        if identity in seen:
            continue
        seen.add(identity)
        tags = {tag.get("code") for tag in resource.get("meta", {}).get("tag", [])}
        if "evidence-grounded-synthetic-assignment" in tags:
            evidence_kind = "synthetic_cross_donor_assignment"
            synthetic = True
        elif "synthetic-variant-reference-context" in tags:
            evidence_kind = "recorded_variant_synthetic_sequence_context"
            synthetic = False
        else:
            evidence_kind = "reviewed_molecular_sequence"
            synthetic = False
        raw_vaf = _extension_value(resource, "urn:onkorag:recorded-vaf")
        try:
            baseline_vaf = float(raw_vaf)
        except (TypeError, ValueError):
            baseline_vaf = None
        if baseline_vaf is not None and not 0 <= baseline_vaf <= 1:
            baseline_vaf = None
        variants.append(
            {
                "id": "variant-" + hashlib.sha256("|".join(map(str, identity)).encode()).hexdigest()[:20],
                "gene": gene,
                "chromosome": chromosome,
                "position": start,
                "reference": reference,
                "alternate": alternate,
                "evidence_kind": evidence_kind,
                "synthetic": synthetic,
                "baseline_vaf": baseline_vaf,
                "source": resource.get("meta", {}).get("source"),
                "source_resource_id": resource.get("id"),
            }
        )
    return variants


def _protein_abundance(bundle):
    values = []
    seen = set()
    for entry in bundle.get("entry", []):
        resource = entry.get("resource", {})
        if resource.get("resourceType") != "Observation":
            continue
        text = str((resource.get("code") or {}).get("text", ""))
        quantity = resource.get("valueQuantity") or {}
        value = quantity.get("value")
        if "protein abundance" not in text.casefold() or not _finite_number(value):
            continue
        coding = ((resource.get("code") or {}).get("coding") or [{}])[0]
        identity = (coding.get("system"), coding.get("code"), quantity.get("code"))
        if identity in seen or not all(isinstance(part, str) and part for part in identity):
            continue
        seen.add(identity)
        values.append(
            {
                "gene": coding["code"],
                "display": text,
                "value": value,
                "unit": quantity.get("unit"),
                "unit_code": quantity.get("code"),
                "system": coding["system"],
                "source_effective": resource.get("effectiveDateTime"),
                "source_resource_id": resource.get("id"),
                "source": resource.get("meta", {}).get("source"),
            }
        )
    return values


def _synthetic_fold_variant(model):
    return {
        "id": "fold-scenario-" + model["job_id"],
        "gene": model.get("gene"),
        "chromosome": None,
        "position": None,
        "reference": None,
        "alternate": None,
        "mutation": model.get("mutation"),
        "evidence_kind": "synthetic_altered_mapping",
        "synthetic": True,
        "baseline_vaf": None,
        "source": model.get("artifact"),
        "source_resource_id": None,
    }


def attach_molecular_states(timeline, bundle, models, fallback_job_ids, policy):
    """Attach deterministic molecular scenario state without changing source facts."""
    if (
        not isinstance(policy, dict)
        or policy.get("reviewed") is not True
        or policy.get("causal_claim") is not False
    ):
        raise ValueError("reviewed fail-closed molecular policy required")
    variants = _source_variants(bundle)
    for job_id in fallback_job_ids:
        if len(variants) >= 2:
            break
        if job_id not in models:
            raise ValueError("synthetic molecular fallback model not verified")
        variants.append(_synthetic_fold_variant(models[job_id]))
    for job_id in sorted(models):
        if len(variants) >= 2:
            break
        if all(row["id"] != "fold-scenario-" + job_id for row in variants):
            variants.append(_synthetic_fold_variant(models[job_id]))
    if len(variants) < 2:
        raise ValueError("at least two reviewed or explicitly synthetic variants required")
    proteins = _protein_abundance(bundle)
    factors = policy.get("temporal_vaf_factors")
    if (
        not isinstance(factors, list)
        or len(factors) != 10
        or not all(_finite_number(value) and value >= 0 for value in factors)
    ):
        raise ValueError("ten deterministic VAF factors required")
    acquisition_index = policy.get("synthetic_acquisition_index")
    loss_index = policy.get("synthetic_loss_index")
    selection_index = policy.get("selection_event_index")
    for point in timeline:
        index = point["index"]
        state_variants = []
        events = []
        for variant in variants:
            synthetic_variant = variant["synthetic"]
            present = not synthetic_variant or acquisition_index <= index < loss_index
            baseline_vaf = variant["baseline_vaf"]
            scenario_vaf = (
                round(min(1.0, baseline_vaf * factors[index]), 6) if baseline_vaf is not None else None
            )
            if synthetic_variant and index == acquisition_index:
                events.append(
                    {
                        "type": "acquisition",
                        "variant_id": variant["id"],
                        "status": "synthetic_scenario",
                        "observed": False,
                    }
                )
            if synthetic_variant and index == loss_index:
                events.append(
                    {
                        "type": "loss",
                        "variant_id": variant["id"],
                        "status": "synthetic_scenario",
                        "observed": False,
                    }
                )
            if not synthetic_variant and baseline_vaf is not None and index == selection_index:
                events.append(
                    {
                        "type": "selection",
                        "variant_id": variant["id"],
                        "status": "synthetic_vaf_trajectory",
                        "observed": False,
                        "causal_claim": False,
                    }
                )
            state_variants.append(
                {
                    **{
                        key: variant.get(key)
                        for key in (
                            "id",
                            "gene",
                            "chromosome",
                            "position",
                            "reference",
                            "alternate",
                            "mutation",
                            "evidence_kind",
                        )
                    },
                    "present_in_scenario": present,
                    "baseline_vaf": baseline_vaf,
                    "scenario_vaf": scenario_vaf if present else None,
                    "vaf_status": "synthetic_from_recorded_baseline"
                    if scenario_vaf is not None and present
                    else "unavailable",
                    "clone_fraction": None,
                    "clone_fraction_status": policy["clone_fraction_policy"],
                    "synthetic": synthetic_variant,
                    "observed_at_timestamp": False,
                    "provenance": {
                        "source": variant.get("source"),
                        "source_resource_id": variant.get("source_resource_id"),
                        "temporal_assignment": "synthetic_not_observed",
                    },
                }
            )
        if index < 3:
            treatment_phase = "pre_careplan_1"
        elif index == 3:
            treatment_phase = "careplan_1_proposal"
        elif index < 7:
            treatment_phase = "between_careplan_proposals"
        elif index == 7:
            treatment_phase = "careplan_2_proposal"
        else:
            treatment_phase = "post_careplan_2_proposal"
        point["molecular_state"] = {
            "status": "synthetic_longitudinal_state",
            "rule_id": policy["id"],
            "observed_at_timestamp": False,
            "patient_fact": False,
            "treatment_phase": treatment_phase,
            "treatment_administered": False,
            "careplan_is_proposal": index in {3, 7},
            "variants": state_variants,
            "events": events,
            "protein_abundance": [
                {
                    **row,
                    "scenario_value": row["value"],
                    "observed_at_timestamp": False,
                    "temporal_status": "carried_forward_not_observed",
                    "uncertainty": "temporal_change_unavailable",
                }
                for row in proteins
            ],
            "gene_expression": {
                "status": "unavailable",
                "measurements": [],
                "reason": policy["gene_expression_policy"],
            },
            "uncertainty": {
                "clone_fraction": policy["clone_fraction_policy"],
                "treatment_effect": "unavailable_no_administration_evidence",
                "causal_claim": False,
            },
            "provenance": {
                "source_kind": "reviewed_local_molecular_evidence_plus_explicit_synthetic_scenario",
                "patient_facts_modified": False,
                "sequences_included": False,
            },
        }
    return timeline


def _resource_hash(resource):
    body = json.dumps(resource, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def validate_source_facts_preserved(source_bundle, generated_bundle):
    """Fail closed unless every original FHIR resource is byte-semantically unchanged."""
    source = Counter(_resource_hash(entry.get("resource", {})) for entry in source_bundle.get("entry", []))
    generated = Counter(
        _resource_hash(entry.get("resource", {})) for entry in generated_bundle.get("entry", [])
    )
    missing = source - generated
    if missing:
        raise ValueError("generated longitudinal bundle overwrote or removed source facts")
    digest = hashlib.sha256(json.dumps(sorted(source.elements()), separators=(",", ":")).encode()).hexdigest()
    return {
        "source_resources": sum(source.values()),
        "preserved_resources": sum(source.values()),
        "source_fact_digest": digest,
        "digest_algorithm": "sha256-canonical-json",
        "all_preserved": True,
    }


def validate_molecular_timeline(timeline):
    """Validate live-facing molecular state invariants and return aggregate counts."""
    if not isinstance(timeline, list) or [point.get("index") for point in timeline] != list(range(10)):
        raise ValueError("molecular timeline indices invalid")
    counts = Counter()
    for point in timeline:
        index = point["index"]
        state = point.get("molecular_state")
        if not isinstance(state, dict):
            raise ValueError("molecular state missing")
        variants = state.get("variants")
        provenance = state.get("provenance")
        uncertainty = state.get("uncertainty")
        if not isinstance(variants, list) or len(variants) < 2:
            raise ValueError("molecular state requires at least two variants")
        if (
            not isinstance(provenance, dict)
            or provenance.get("patient_facts_modified") is not False
            or provenance.get("sequences_included") is not False
        ):
            raise ValueError("molecular state provenance invalid")
        if not isinstance(uncertainty, dict) or uncertainty.get("causal_claim") is not False:
            raise ValueError("molecular state uncertainty invalid")
        if state.get("observed_at_timestamp") is not False or state.get("patient_fact") is not False:
            raise ValueError("synthetic molecular state mislabeled as observed")
        if state.get("treatment_administered") is not False:
            raise ValueError("administered therapy inferred without evidence")
        expected_phase = (
            "pre_careplan_1"
            if index < 3
            else "careplan_1_proposal"
            if index == 3
            else "between_careplan_proposals"
            if index < 7
            else "careplan_2_proposal"
            if index == 7
            else "post_careplan_2_proposal"
        )
        if state.get("treatment_phase") != expected_phase or state.get("careplan_is_proposal") is not (
            index in {3, 7}
        ):
            raise ValueError("molecular treatment phase invalid")
        if (point.get("careplan_id") is not None) is not (index in {3, 7}):
            raise ValueError("CarePlan proposal index invalid")
        for variant in variants:
            if variant.get("observed_at_timestamp") is not False or not isinstance(
                variant.get("provenance"), dict
            ):
                raise ValueError("variant provenance invalid")
            if "clone_fraction_status" not in variant or "vaf_status" not in variant:
                raise ValueError("variant uncertainty incomplete")
        if any(event.get("observed") is not False for event in state.get("events", [])):
            raise ValueError("molecular event mislabeled as observed")
        if any(row.get("observed_at_timestamp") is not False for row in state.get("protein_abundance", [])):
            raise ValueError("protein abundance temporal state mislabeled as observed")
        counts["states"] += 1
        counts["variant_states"] += len(variants)
        counts["events"] += len(state.get("events", []))
        counts["protein_states"] += len(state.get("protein_abundance", []))
        counts["gene_expression_measurements"] += len(
            (state.get("gene_expression") or {}).get("measurements", [])
        )
    return dict(counts)


def _safe_proposal_components(plan):
    if (
        not isinstance(plan, dict)
        or plan.get("resourceType") != "CarePlan"
        or plan.get("status") != "draft"
        or plan.get("intent") != "proposal"
    ):
        return []
    contained = {
        "#" + str(row.get("id")): row
        for row in plan.get("contained", [])
        if isinstance(row, dict) and row.get("id")
    }
    output = []
    for request in plan.get("contained", []):
        if not isinstance(request, dict) or request.get("resourceType") != "MedicationRequest":
            continue
        concept = request.get("medicationCodeableConcept") or {}
        medication = concept.get("text") or ((concept.get("coding") or [{}])[0].get("display"))
        reference = (request.get("medicationReference") or {}).get("reference")
        if not medication and reference in contained:
            target = contained[reference]
            target_concept = target.get("code") or {}
            medication = target_concept.get("text") or (
                (target_concept.get("coding") or [{}])[0].get("display")
            )
        if not isinstance(medication, str) or not medication.strip():
            continue
        for dosage in request.get("dosageInstruction", []) or [{}]:
            route = (dosage.get("route") or {}).get("text")
            timing = ((dosage.get("timing") or {}).get("code") or {}).get("text")
            quantity = (dosage.get("doseAndRate") or [{}])[0].get("doseQuantity") or {}
            dose_value, dose_unit = quantity.get("value"), quantity.get("unit")
            dose_kind = "protocol_reference_dose"
            if not _finite_number(dose_value) or not isinstance(dose_unit, str) or not dose_unit:
                dose_value = dose_unit = None
                for extension in dosage.get("extension", []):
                    if extension.get("url") == "urn:onkorag:target-auc":
                        auc = extension.get("valueQuantity") or {}
                        if _finite_number(auc.get("value")) and isinstance(auc.get("unit"), str):
                            dose_value, dose_unit, dose_kind = (
                                auc["value"],
                                auc["unit"],
                                "protocol_target_auc",
                            )
                            break
            output.append(
                {
                    "medication": medication.strip().casefold(),
                    "dose_value": dose_value,
                    "dose_unit": dose_unit,
                    "dose_kind": dose_kind if dose_value is not None else "unavailable",
                    "route": route if isinstance(route, str) else None,
                    "timing": timing if isinstance(timing, str) else None,
                    "source_request_id": request.get("id"),
                    "status": "proposal_only_not_administered",
                    "clinical_advice": False,
                }
            )
    unique = {}
    for row in output:
        identity = (row["medication"], row["dose_value"], row["dose_unit"], row["route"], row["timing"])
        unique.setdefault(identity, row)
    return list(unique.values())


def _action_resource_references(action):
    references = []
    reference = (action.get("resource") or {}).get("reference") if isinstance(action, dict) else None
    if isinstance(reference, str) and reference.startswith("#"):
        references.append(reference[1:])
    for child in action.get("action", []) if isinstance(action, dict) else []:
        references.extend(_action_resource_references(child))
    return references


def _safe_proposal_regimens(plan):
    """Preserve RequestGroup alternative boundaries instead of flattening all drugs."""
    components = _safe_proposal_components(plan)
    by_request = {row.get("source_request_id"): row for row in components if row.get("source_request_id")}
    regimens = []
    for group in plan.get("contained", []) if isinstance(plan, dict) else []:
        if not isinstance(group, dict) or group.get("resourceType") != "RequestGroup":
            continue
        for action in group.get("action", []):
            alternatives = (
                action.get("action", [])
                if action.get("selectionBehavior") in {"at-most-one", "exactly-one", "one-or-more"}
                else []
            )
            for alternative in alternatives:
                regimen = [
                    by_request[request_id]
                    for request_id in _action_resource_references(alternative)
                    if request_id in by_request
                ]
                if regimen:
                    regimens.append(regimen)
    return regimens or [[row] for row in components]


def _regimen_signature(regimen):
    return tuple(
        (row["medication"], row["dose_value"], row["dose_unit"], row["route"], row["timing"])
        for row in regimen
    )


def _proposal_sources(case):
    return {
        3: _safe_proposal_regimens(case.get("careplan")),
        7: _safe_proposal_regimens(case.get("generated_careplan")),
    }


def _select_longitudinal_proposals(regimens, seed):
    first_options = regimens.get(3, [])
    second_options = regimens.get(7, [])
    first = first_options[seed % len(first_options)] if first_options else []
    second = second_options[(seed // 7) % len(second_options)] if second_options else []
    if second_options and len({_regimen_signature(row) for row in second_options}) > 1:
        first_signature = _regimen_signature(first)
        start = (seed // 7) % len(second_options)
        second = next(
            (
                second_options[(start + offset) % len(second_options)]
                for offset in range(len(second_options))
                if _regimen_signature(second_options[(start + offset) % len(second_options)])
                != first_signature
            ),
            second,
        )
    return {3: first, 7: second}


def _enrich_synthetic_careplan(plan, components, policy, index):
    if (
        plan.get("resourceType") != "CarePlan"
        or plan.get("status") != "draft"
        or plan.get("intent") != "proposal"
    ):
        raise ValueError("synthetic CarePlan must remain a draft proposal")
    plan["description"] = (
        "Synthetic training proposal using reviewed protocol-reference components; not administered therapy, individualized dosing, or clinical advice."
    )
    plan.setdefault("meta", {}).setdefault("tag", []).extend(
        [
            {"system": FHIR_PROVENANCE, "code": "proposal-only-not-administered"},
            {"system": FHIR_PROVENANCE, "code": "not-clinical-dosing-advice"},
            {"system": FHIR_PROVENANCE, "code": "toy-study-overlay"},
        ]
    )
    plan.setdefault("extension", []).extend(
        [
            {"url": "urn:onkorag:synthetic-study-rule-id", "valueString": policy["id"]},
            {"url": "urn:onkorag:clinical-administration-inferred", "valueBoolean": False},
            {"url": "urn:onkorag:clinical-dosing-advice", "valueBoolean": False},
        ]
    )
    plan["activity"] = []
    plan["contained"] = []
    for offset, component in enumerate(components):
        request_id = f"synthetic-proposal-{index}-{offset}"
        dosage = {"text": "Protocol-reference proposal only; not individualized or administered."}
        if component["route"]:
            dosage["route"] = {"text": component["route"]}
        if component["timing"]:
            dosage["timing"] = {"code": {"text": component["timing"]}}
        if component["dose_value"] is not None:
            dosage["doseAndRate"] = [
                {"doseQuantity": {"value": component["dose_value"], "unit": component["dose_unit"]}}
            ]
        request = {
            "resourceType": "MedicationRequest",
            "id": request_id,
            "status": "draft",
            "intent": "proposal",
            "medicationCodeableConcept": {"text": component["medication"]},
            "subject": deepcopy(plan["subject"]),
            "authoredOn": plan["created"],
            "dosageInstruction": [dosage],
            "note": [
                {
                    "text": "Synthetic toy proposal; not evidence of prescription, dispensing, administration, benefit, or safe dose."
                }
            ],
            "extension": [
                {"url": "urn:onkorag:dose-kind", "valueCode": component["dose_kind"]},
                {"url": "urn:onkorag:observed", "valueBoolean": False},
            ],
        }
        plan["contained"].append(request)
        plan["activity"].append({"reference": {"reference": "#" + request_id}})
    return plan


def attach_synthetic_study_states(timeline, generated_bundle, case, patient_key, policy):
    if (
        not isinstance(policy, dict)
        or policy.get("reviewed") is not True
        or policy.get("clinical_administration_inferred") is not False
        or policy.get("causal_claim") is not False
    ):
        raise ValueError("reviewed fail-closed synthetic study policy required")
    arms = policy.get("arms")
    if not isinstance(arms, list) or len(arms) < 3:
        raise ValueError("heterogeneous study arms required")
    seed = int(hashlib.sha256((policy["id"] + "|" + patient_key).encode()).hexdigest()[:16], 16)
    arm = arms[seed % len(arms)]
    proposal_sources = _select_longitudinal_proposals(_proposal_sources(case), seed)
    resource_map = {
        entry.get("resource", {}).get("id"): entry.get("resource", {})
        for entry in generated_bundle.get("entry", [])
    }
    for point in timeline:
        if point["index"] in {3, 7}:
            _enrich_synthetic_careplan(
                resource_map[point["careplan_id"]], proposal_sources[point["index"]], policy, point["index"]
            )
    baseline = 30.0 + (seed % 4000) / 100.0
    arm_curve = {
        "proposal_sequence_a": [1.00, 1.05, 1.10, 1.15, 1.02, 0.88, 0.76, 0.72, 0.80, 0.92],
        "proposal_sequence_b": [1.00, 1.03, 1.08, 1.12, 1.08, 1.02, 0.98, 1.04, 0.94, 0.86],
        "observation_only": [1.00, 1.04, 1.09, 1.14, 1.18, 1.23, 1.28, 1.34, 1.40, 1.47],
    }[arm]
    dropout_index = 8 if seed % 7 == 0 else 9 if seed % 11 == 0 else None
    metastatic_pool = ["bone", "liver", "lung", "lymph_node"]
    sites = sorted({metastatic_pool[(seed >> shift) % len(metastatic_pool)] for shift in (0, 3)})
    comorbidity_pool = [
        "hypertension",
        "type_2_diabetes",
        "chronic_kidney_disease",
        "none_recorded_in_toy_state",
    ]
    comorbidities = [comorbidity_pool[(seed >> 5) % len(comorbidity_pool)]]
    prior_sum = baseline
    pfs_event_index = 6 + seed % 4 if arm == "observation_only" else (8 + seed % 2 if seed % 5 == 0 else None)
    os_event_index = 9 if seed % 17 == 0 else None
    for point in timeline:
        index = point["index"]
        followup_available = dropout_index is None or index < dropout_index
        lesion_sum = round(baseline * arm_curve[index], 1)
        change = 100.0 * (lesion_sum - baseline) / baseline
        if change <= -30:
            recist = "PR"
        elif change >= 20 and lesion_sum - baseline >= 5:
            recist = "PD"
        else:
            recist = "SD"
        direction = (
            "progression" if lesion_sum > prior_sum else "regression" if lesion_sum < prior_sum else "stable"
        )
        proposal_index = 7 if index >= 7 else 3 if index >= 3 else None
        proposals = proposal_sources.get(proposal_index, []) if proposal_index is not None else []
        exposed = arm != "observation_only" and index > (3 if arm == "proposal_sequence_a" else 7)
        adherence = (
            None
            if not exposed or not followup_available
            else round(0.65 + ((seed + index * 13) % 31) / 100.0, 2)
        )
        dose_modifier = None if not exposed else (0.75 if (seed + index) % 9 == 0 else 1.0)
        missing_assay = not followup_available or (seed + index * 5) % 13 == 0
        adverse_events = []
        if exposed and followup_available and (seed + index) % 4 == 0:
            adverse_events.append(
                {
                    "term": ["fatigue", "nausea", "neutrophil_count_decreased"][(seed + index) % 3],
                    "ctcae_grade": 1 + (seed + index) % 3,
                    "observed": False,
                    "synthetic": True,
                }
            )
        point["synthetic_study_state"] = {
            "status": "toy_synthetic_not_observed",
            "rule_id": policy["id"],
            "arm": arm,
            "nonrandomized_assignment": True,
            "confounding": {
                "performance_status": "synthetic_ECOG_" + str((seed + index // 4) % 4),
                "comorbidities": comorbidities,
                "metastatic_sites": sites,
                "baseline_disease_burden_mm": baseline,
                "arm_assignment_is_confounding_prone": True,
            },
            "exposure": {
                "synthetic": True,
                "observed": False,
                "exposed": exposed,
                "proposal_context_index": proposal_index,
                "components": proposals,
                "adherence_fraction": adherence,
                "dose_modifier": dose_modifier,
                "dose_change": "toy_reduction"
                if dose_modifier == 0.75
                else "none"
                if exposed
                else "not_exposed",
                "clinical_administration_inferred": False,
                "clinical_dosing_advice": False,
            },
            "disease": {
                "lesions": [
                    {"id": "target-1", "site": sites[0], "longest_diameter_mm": round(lesion_sum * 0.6, 1)},
                    {"id": "target-2", "site": sites[-1], "longest_diameter_mm": round(lesion_sum * 0.4, 1)},
                ],
                "sum_longest_diameter_mm": lesion_sum,
                "change_from_baseline_percent": round(change, 1),
                "recist_category": recist,
                "trajectory_direction": direction,
                "recist_status": "toy_derived_not_clinically_assessed",
            },
            "adverse_events": adverse_events,
            "organ_function": None
            if not followup_available
            else {
                "egfr_ml_min_1_73m2": round(65 + (seed % 35) - index * 0.4, 1),
                "bilirubin_uln_ratio": round(0.5 + ((seed + index) % 8) / 10, 2),
                "neutrophils_10e9_l": round(2.0 + ((seed + index * 3) % 30) / 10, 2),
                "synthetic": True,
                "observed": False,
            },
            "assay": {
                "platform": "toy_targeted_panel",
                "specimen": "synthetic_plasma" if seed % 2 else "synthetic_tissue",
                "collection_day": index * 30,
                "missing": missing_assay,
                "detection_limit": None,
                "metadata_status": "synthetic_assumption",
            },
            "endpoints": {
                "pfs_event": pfs_event_index == index,
                "pfs_censored": index == 9 and pfs_event_index is None,
                "os_event": os_event_index == index,
                "os_censored": index == 9 and os_event_index is None,
                "endpoint_status": "toy_synthetic_not_clinical",
            },
            "followup": {
                "available": followup_available,
                "dropout": dropout_index == index,
                "dropout_index": dropout_index,
                "missing_after_dropout": not followup_available,
            },
            "missingness": {
                "assay_missing": missing_assay,
                "organ_function_missing": not followup_available,
                "mechanism": "synthetic_nonrandom" if dropout_index is not None else "synthetic_intermittent",
            },
            "provenance": {
                "synthetic": True,
                "toy": True,
                "observed": False,
                "source_facts_modified": False,
                "clinical_ground_truth": False,
                "assumption_flags": policy["assumption_flags"],
            },
        }
        prior_sum = lesion_sum
    return timeline


def validate_synthetic_study_timeline(timeline, generated_bundle):
    if not isinstance(timeline, list) or [point.get("index") for point in timeline] != list(range(10)):
        raise ValueError("synthetic study timeline invalid")
    resources = {
        entry.get("resource", {}).get("id"): entry.get("resource", {})
        for entry in generated_bundle.get("entry", [])
    }
    counts = Counter()
    arm = None
    for point in timeline:
        index = point["index"]
        state = point.get("synthetic_study_state")
        if not isinstance(state, dict) or state.get("status") != "toy_synthetic_not_observed":
            raise ValueError("synthetic study state missing")
        if arm is None:
            arm = state.get("arm")
        elif state.get("arm") != arm:
            raise ValueError("study arm changed within patient timeline")
        provenance = state.get("provenance") or {}
        exposure = state.get("exposure") or {}
        if (
            provenance.get("synthetic") is not True
            or provenance.get("toy") is not True
            or provenance.get("observed") is not False
            or provenance.get("source_facts_modified") is not False
        ):
            raise ValueError("synthetic study provenance invalid")
        if (
            exposure.get("clinical_administration_inferred") is not False
            or exposure.get("clinical_dosing_advice") is not False
        ):
            raise ValueError("synthetic exposure mislabeled as clinical")
        adherence = exposure.get("adherence_fraction")
        if adherence is not None and (not _finite_number(adherence) or not 0 <= adherence <= 1):
            raise ValueError("synthetic adherence invalid")
        if exposure.get("dose_modifier") not in (None, 0.75, 1.0):
            raise ValueError("synthetic dose modifier invalid")
        for component in exposure.get("components", []):
            if (
                component.get("status") != "proposal_only_not_administered"
                or component.get("clinical_advice") is not False
            ):
                raise ValueError("proposal component safety flags invalid")
        disease = state.get("disease") or {}
        lesions = disease.get("lesions")
        if (
            not isinstance(lesions, list)
            or len(lesions) < 2
            or disease.get("recist_category") not in {"CR", "PR", "SD", "PD"}
        ):
            raise ValueError("toy RECIST state invalid")
        if any(
            not _finite_number(row.get("longest_diameter_mm")) or row["longest_diameter_mm"] < 0
            for row in lesions
        ):
            raise ValueError("toy lesion measurement invalid")
        if disease.get("recist_status") != "toy_derived_not_clinically_assessed":
            raise ValueError("RECIST provenance invalid")
        for adverse in state.get("adverse_events", []):
            if (
                adverse.get("synthetic") is not True
                or adverse.get("observed") is not False
                or adverse.get("ctcae_grade") not in {1, 2, 3, 4, 5}
            ):
                raise ValueError("toy CTCAE event invalid")
        if state.get("endpoints", {}).get("endpoint_status") != "toy_synthetic_not_clinical":
            raise ValueError("toy endpoint provenance invalid")
        if index in {3, 7}:
            plan = resources.get(point.get("careplan_id"))
            if not plan or plan.get("status") != "draft" or plan.get("intent") != "proposal":
                raise ValueError("CarePlan proposal missing")
            if any(
                row.get("resourceType") != "MedicationRequest"
                or row.get("status") != "draft"
                or row.get("intent") != "proposal"
                for row in plan.get("contained", [])
            ):
                raise ValueError("CarePlan medication proposal invalid")
            counts["careplans"] += 1
            counts["medication_proposals"] += len(plan.get("contained", []))
        elif point.get("careplan_id") is not None:
            raise ValueError("CarePlan outside proposal indices")
        counts["states"] += 1
        counts["exposed_states"] += bool(exposure.get("exposed"))
        counts["dose_change_states"] += exposure.get("dose_change") == "toy_reduction"
        counts["adverse_events"] += len(state.get("adverse_events", []))
        counts["dropouts"] += bool(state.get("followup", {}).get("dropout"))
        counts["pfs_events"] += bool(state.get("endpoints", {}).get("pfs_event"))
        counts["os_events"] += bool(state.get("endpoints", {}).get("os_event"))
        counts["assay_missing_states"] += bool(state.get("missingness", {}).get("assay_missing"))
    counts["arm"] = arm
    return dict(counts)


def materialize_cohort(root: Path, generator_rules, output: Path):
    source = root / "experiments/evidence-variants-reviewed"
    manifest = json.loads((source / "input-manifest.json").read_text(encoding="utf-8"))
    cases_out = output / "cases"
    cases_out.mkdir(parents=True, exist_ok=True)
    output_manifest = []
    models = _completed_fold_models(root)
    case_links = _case_fold_links(root, set(models))
    synthetic_scenario = sorted(models)[0]
    fold_rows = []
    source_fact_digests = []
    study_arm_counts = Counter()
    totals = {
        "patients": 0,
        "timestamps": 0,
        "observations": 0,
        "careplans": 0,
        "medication_administrations": 0,
        "fold_eligibility_records": 0,
        "verified_mapping_timepoints": 0,
        "synthetic_altered_mapping_timepoints": 0,
        "molecular_states": 0,
        "molecular_variant_states": 0,
        "molecular_events": 0,
        "protein_abundance_states": 0,
        "gene_expression_measurements": 0,
        "synthetic_study_states": 0,
        "synthetic_exposed_states": 0,
        "synthetic_dose_change_states": 0,
        "synthetic_adverse_events": 0,
        "synthetic_dropouts": 0,
        "synthetic_pfs_events": 0,
        "synthetic_os_events": 0,
        "synthetic_assay_missing_states": 0,
        "medication_proposals": 0,
        "clinical_decision_states": 0,
        "clinical_imaging_reports": 0,
        "clinical_patient_reported_outcomes": 0,
        "clinical_medication_administrations": 0,
        "clinical_procedures": 0,
        "clinical_treatment_changes": 0,
        "clinical_decision_alternatives": 0,
    }
    for item in manifest:
        case_id = item["case_id"]
        case_path = source / "cases" / (case_id + ".json")
        case = json.loads(case_path.read_text(encoding="utf-8")) if case_path.exists() else {}
        bundle = case.get("bundle")
        if not bundle:
            bundle = json.loads((source / "bundles" / (case_id + ".json")).read_text(encoding="utf-8"))
        result = generate_longitudinal(
            bundle, case_id, "2025-01-01T00:00:00Z", generator_rules, cadence_days=30
        )
        jobs = case_links.get(case_id, [])
        attach_fold_eligibility(result["timeline"], jobs, models, synthetic_scenario)
        attach_molecular_states(
            result["timeline"],
            bundle,
            models,
            jobs or [synthetic_scenario],
            generator_rules["molecular_state_policy"],
        )
        attach_synthetic_study_states(
            result["timeline"], result["bundle"], case, case_id, generator_rules["synthetic_study_policy"]
        )
        enrich_clinical_decision_layer(
            result["timeline"], result["bundle"], case_id, generator_rules["clinical_decision_policy"]
        )
        molecular_validation = validate_molecular_timeline(result["timeline"])
        study_validation = validate_synthetic_study_timeline(result["timeline"], result["bundle"])
        clinical_validation = validate_clinical_decision_layer(result["timeline"], result["bundle"])
        preservation = validate_source_facts_preserved(bundle, result["bundle"])
        source_fact_digests.append(preservation["source_fact_digest"])
        observations = sum(len(point["observation_ids"]) for point in result["timeline"])
        careplans = sum(point["careplan_id"] is not None for point in result["timeline"])
        payload = {
            "case_id": case_id,
            "timeline": result["timeline"],
            "bundle": result["bundle"],
            "provenance": result["provenance"],
        }
        (cases_out / (case_id + ".json")).write_text(
            json.dumps(payload, separators=(",", ":")), encoding="utf-8"
        )
        mapping_kind = result["timeline"][0]["fold_eligibility"]["mapping_kind"]
        output_manifest.append(
            {
                "case_id": case_id,
                "timestamps": 10,
                "careplan_indices": [3, 7],
                "observations": observations,
                "careplans": careplans,
                "fold_eligibility_records": 10,
                "fold_mapping_kind": mapping_kind,
            }
        )
        fold_rows.extend(
            {
                "case_id": case_id,
                "index": point["index"],
                "timestamp": point["timestamp"],
                **point["fold_eligibility"],
            }
            for point in result["timeline"]
        )
        totals["patients"] += 1
        totals["timestamps"] += 10
        totals["observations"] += observations
        totals["careplans"] += careplans
        totals["fold_eligibility_records"] += 10
        totals["verified_mapping_timepoints" if jobs else "synthetic_altered_mapping_timepoints"] += 10
        totals["molecular_states"] += molecular_validation["states"]
        totals["molecular_variant_states"] += molecular_validation["variant_states"]
        totals["molecular_events"] += molecular_validation["events"]
        totals["protein_abundance_states"] += molecular_validation["protein_states"]
        totals["gene_expression_measurements"] += molecular_validation["gene_expression_measurements"]
        totals["synthetic_study_states"] += study_validation["states"]
        totals["clinical_decision_states"] += clinical_validation["states"]
        totals["clinical_imaging_reports"] += clinical_validation["imaging_reports"]
        totals["clinical_patient_reported_outcomes"] += clinical_validation["patient_reported_outcomes"]
        totals["clinical_medication_administrations"] += clinical_validation["medication_administrations"]
        totals["clinical_procedures"] += clinical_validation["procedures"]
        totals["clinical_treatment_changes"] += clinical_validation["treatment_changes"]
        totals["clinical_decision_alternatives"] += clinical_validation["decision_alternatives"]
        totals["synthetic_exposed_states"] += study_validation["exposed_states"]
        totals["synthetic_dose_change_states"] += study_validation["dose_change_states"]
        totals["synthetic_adverse_events"] += study_validation["adverse_events"]
        totals["synthetic_dropouts"] += study_validation["dropouts"]
        totals["synthetic_pfs_events"] += study_validation["pfs_events"]
        totals["synthetic_os_events"] += study_validation["os_events"]
        totals["synthetic_assay_missing_states"] += study_validation["assay_missing_states"]
        totals["medication_proposals"] += study_validation["medication_proposals"]
        study_arm_counts[study_validation["arm"]] += 1
        totals.setdefault("source_resources_preserved", 0)
        totals["source_resources_preserved"] += preservation["preserved_resources"]
    output.mkdir(parents=True, exist_ok=True)
    (output / "input-manifest.json").write_text(json.dumps(output_manifest, indent=2), encoding="utf-8")
    if len(fold_rows) != 1280 or len({(row["case_id"], row["index"]) for row in fold_rows}) != 1280:
        raise ValueError("fold eligibility coverage incomplete")
    index_payload = {
        "models": models,
        "timestamp_folds": fold_rows,
        "provenance": {
            "patient_facts_modified": False,
            "sequences_included": False,
            "synthetic_mappings_observed": False,
            "gpu_jobs_launched": 0,
        },
    }
    (output / "timestamp-fold-index.json").write_text(json.dumps(index_payload, indent=2), encoding="utf-8")
    summary = {
        **totals,
        "source_dataset": source.name,
        "patient_facts_modified": False,
        "clinical_ground_truth": False,
        "drug_effects_quantified": False,
        "progression_biomarker_effects_quantified": False,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    audit = {
        "status": "valid",
        "patients": totals["patients"],
        "timestamps": totals["timestamps"],
        "fold_eligibility_records": totals["fold_eligibility_records"],
        "verified_mapping_timepoints": totals["verified_mapping_timepoints"],
        "synthetic_altered_mapping_timepoints": totals["synthetic_altered_mapping_timepoints"],
        "completed_model_artifacts": len(models),
        "careplans": totals["careplans"],
        "careplan_indices": [3, 7],
        "patient_facts_modified": False,
        "sequences_included": False,
        "synthetic_data_labeled_observed": False,
        "gpu_jobs_launched": 0,
    }
    (output / "fold-eligibility-audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    molecular_audit = {
        "status": "valid",
        "patients": totals["patients"],
        "timestamps": totals["timestamps"],
        "molecular_states": totals["molecular_states"],
        "molecular_variant_states": totals["molecular_variant_states"],
        "molecular_events": totals["molecular_events"],
        "protein_abundance_states": totals["protein_abundance_states"],
        "gene_expression_measurements": totals["gene_expression_measurements"],
        "minimum_variants_per_state": 2,
        "careplans": totals["careplans"],
        "careplan_indices": [3, 7],
        "patient_facts_modified": False,
        "sequences_included": False,
        "temporal_states_observed": False,
        "clone_fraction_policy": generator_rules["molecular_state_policy"]["clone_fraction_policy"],
        "treatment_administration_inferred": False,
        "gpu_jobs_launched": 0,
    }
    (output / "molecular-state-audit.json").write_text(
        json.dumps(molecular_audit, indent=2), encoding="utf-8"
    )
    preservation_digest = hashlib.sha256(
        json.dumps(sorted(source_fact_digests), separators=(",", ":")).encode()
    ).hexdigest()
    live_summary = {
        "status": "valid",
        "patients": totals["patients"],
        "timestamps": totals["timestamps"],
        "molecular_states": totals["molecular_states"],
        "minimum_variants_per_state": 2,
        "molecular_variant_states": totals["molecular_variant_states"],
        "molecular_events": totals["molecular_events"],
        "protein_abundance_states": totals["protein_abundance_states"],
        "gene_expression_measurements": totals["gene_expression_measurements"],
        "careplan_proposal_indices": [3, 7],
        "administered_therapy_inferred": False,
        "temporal_states_observed": False,
        "patient_facts_modified": False,
        "source_resources_preserved": totals["source_resources_preserved"],
        "source_fact_preservation": {
            "all_preserved": True,
            "digest_algorithm": "sha256-canonical-json",
            "cohort_digest": preservation_digest,
        },
        "gpu_jobs_launched": 0,
        "external_requests": 0,
    }
    (output / "molecular-state-live-summary.json").write_text(
        json.dumps(live_summary, indent=2), encoding="utf-8"
    )
    study_audit = {
        "status": "valid",
        "patients": totals["patients"],
        "timestamps": totals["timestamps"],
        "synthetic_study_states": totals["synthetic_study_states"],
        "study_arm_counts": dict(sorted(study_arm_counts.items())),
        "synthetic_exposed_states": totals["synthetic_exposed_states"],
        "synthetic_dose_change_states": totals["synthetic_dose_change_states"],
        "synthetic_adverse_events": totals["synthetic_adverse_events"],
        "synthetic_dropouts": totals["synthetic_dropouts"],
        "synthetic_pfs_events": totals["synthetic_pfs_events"],
        "synthetic_os_events": totals["synthetic_os_events"],
        "synthetic_assay_missing_states": totals["synthetic_assay_missing_states"],
        "medication_proposals": totals["medication_proposals"],
        "careplans": totals["careplans"],
        "careplan_indices": [3, 7],
        "source_resources_preserved": totals["source_resources_preserved"],
        "patient_facts_modified": False,
        "clinical_administration_inferred": False,
        "clinical_dosing_advice": False,
        "clinical_ground_truth": False,
        "external_requests": 0,
        "gpu_jobs_launched": 0,
    }
    (output / "synthetic-study-audit.json").write_text(json.dumps(study_audit, indent=2), encoding="utf-8")
    clinical_audit = {
        "status": "valid",
        "patients": totals["patients"],
        "timestamps": totals["timestamps"],
        "clinical_decision_states": totals["clinical_decision_states"],
        "imaging_reports": totals["clinical_imaging_reports"],
        "patient_reported_outcomes": totals["clinical_patient_reported_outcomes"],
        "synthetic_medication_administrations": totals["clinical_medication_administrations"],
        "procedures": totals["clinical_procedures"],
        "treatment_changes": totals["clinical_treatment_changes"],
        "decision_alternatives": totals["clinical_decision_alternatives"],
        "domains": generator_rules["clinical_decision_policy"]["domains"],
        "source_resources_preserved": totals["source_resources_preserved"],
        "patient_facts_modified": False,
        "clinical_ground_truth": False,
        "resources_labeled_observed": False,
        "external_requests": 0,
        "gpu_jobs_launched": 0,
    }
    (output / "clinical-decision-audit.json").write_text(
        json.dumps(clinical_audit, indent=2), encoding="utf-8"
    )
    return summary
