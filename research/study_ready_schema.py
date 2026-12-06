"""Fail-closed metadata contract for synthetic longitudinal oncology studies."""

from __future__ import annotations

import copy
import hashlib
import json
from typing import Any
from urllib.parse import urlparse


SCHEMA = "onkorag.synthetic_oncology_study_ready.v1"
VERSION = "synthetic-oncology-study-ready-2026-11-07"


def _source(source_id: str, title: str, url: str, doi: str | None, role: str) -> dict[str, Any]:
    return {"id": source_id, "title": title, "url": url, "doi": doi, "role": role}


def default_study_ready_schema() -> dict[str, Any]:
    sources = [
        _source("recist_1_1", "Revised RECIST guideline version 1.1",
                "https://pubmed.ncbi.nlm.nih.gov/19097774/", "10.1016/j.ejca.2008.10.026", "response standard"),
        _source("nci_ctcae_6", "NCI Common Terminology Criteria for Adverse Events version 6.0",
                "https://dctd.cancer.gov/research/ctep-trials/for-sites/adverse-events", None, "toxicity standard"),
        _source("oken_ecog", "Toxicity and response criteria of the Eastern Cooperative Oncology Group",
                "https://pubmed.ncbi.nlm.nih.gov/7165009/", "10.1097/00000421-198212000-00014", "performance-status standard"),
        _source("strobe", "Strengthening the Reporting of Observational Studies in Epidemiology",
                "https://pmc.ncbi.nlm.nih.gov/articles/PMC2020495/", "10.1371/journal.pmed.0040296", "confounding and missingness reporting"),
        _source("dawson_ctdna", "Analysis of circulating tumor DNA to monitor metastatic breast cancer",
                "https://pubmed.ncbi.nlm.nih.gov/23484797/", "10.1056/NEJMoa1213261", "assay and longitudinal ctDNA context"),
    ]
    domains = {
        "treatment_exposure": ["line_number", "drug_code", "intent", "start_time", "stop_time", "interruption_intervals", "dose_reference", "administration_status", "adherence_measure", "adherence_uncertainty"],
        "response": ["recist_version", "assessment_time", "target_lesion_method", "response_category", "progression_basis", "assessor", "confirmation_status"],
        "toxicity": ["ctcae_version", "adverse_event_term", "grade", "onset_time", "resolution_time", "attribution_status", "seriousness"],
        "performance_status": ["scale", "score", "assessment_time", "assessor"],
        "baseline_context": ["comorbidity_code", "comorbidity_status", "organ_function_observation", "observation_code", "unit", "reference_range", "metastatic_site_code", "ascertainment_time"],
        "molecular_assay": ["assay_name", "assay_version", "specimen_type", "collection_time", "tumor_fraction_or_purity", "purity_method", "variant_identifier", "vaf", "detection_limit", "copy_number_context", "uncertainty"],
        "outcome": ["endpoint_name", "time_origin", "event_time", "event_status", "censor_time", "censor_reason", "competing_event"],
        "design_validity": ["estimand", "exposure_window", "outcome_window", "confounder_set", "confounder_measurement_times", "selection_mechanism", "missingness_indicator", "missingness_reason", "imputation_policy", "sensitivity_analysis"],
    }
    schema = {
        "schema": SCHEMA,
        "version": VERSION,
        "synthetic_only": True,
        "sources": sources,
        "domains": domains,
        "value_evidence_classes": {
            "observed_public_aggregate": "Numeric value copied from a cited public aggregate source; source id and denominator required.",
            "observed_local": "Numeric value measured locally; provenance pointer, unit and time required.",
            "derived": "Deterministic derivation; inputs and method required.",
            "explicit_toy_assumption": "Unsupported numeric toy value; rationale required and literature_backed must be false.",
            "unavailable": "No numeric value represented.",
        },
        "global_constraints": [
            "No unsupported numeric value may be silently defaulted.",
            "A careplan proposal is not a medication administration.",
            "RECIST, CTCAE and ECOG versions must be recorded with every coded assessment.",
            "Unknown, missing, censored and not-applicable are distinct states.",
            "VAF is not clone fraction without purity, copy number, assay and shedding context.",
            "Study-ready does not mean clinically valid or causally identified.",
        ],
    }
    validate_schema(schema)
    return schema


def validate_schema(schema: dict[str, Any]) -> None:
    if not isinstance(schema, dict) or schema.get("schema") != SCHEMA or schema.get("version") != VERSION:
        raise ValueError("unsupported study-ready schema")
    if schema.get("synthetic_only") is not True:
        raise ValueError("study-ready schema must remain synthetic-only")
    sources = schema.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("sources required")
    ids: set[str] = set()
    for source in sources:
        if not isinstance(source, dict) or not isinstance(source.get("id"), str) or source["id"] in ids:
            raise ValueError("invalid source")
        ids.add(source["id"])
        parsed = urlparse(source.get("url", ""))
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("public HTTPS source required")
    required_domains = {"treatment_exposure", "response", "toxicity", "performance_status", "baseline_context", "molecular_assay", "outcome", "design_validity"}
    domains = schema.get("domains")
    if not isinstance(domains, dict) or set(domains) != required_domains:
        raise ValueError("study-ready domains incomplete")
    if any(not isinstance(fields, list) or not fields or len(fields) != len(set(fields)) for fields in domains.values()):
        raise ValueError("domain fields must be unique nonempty lists")


def schema_sha256(schema: dict[str, Any]) -> str:
    validate_schema(schema)
    raw = json.dumps(schema, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def validate_numeric_evidence(value: Any, evidence: dict[str, Any]) -> dict[str, Any]:
    """Validate evidence attached to one numeric synthetic-study value."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("numeric value required")
    if not isinstance(evidence, dict):
        raise ValueError("numeric evidence required")
    kind = evidence.get("kind")
    if kind == "observed_public_aggregate":
        if not isinstance(evidence.get("source_id"), str) or not isinstance(evidence.get("denominator"), int) or evidence["denominator"] <= 0:
            raise ValueError("public aggregate requires source and denominator")
    elif kind == "observed_local":
        if not all(isinstance(evidence.get(key), str) and evidence[key] for key in ("provenance", "unit", "time")):
            raise ValueError("local observation requires provenance, unit and time")
    elif kind == "derived":
        if not isinstance(evidence.get("method"), str) or not isinstance(evidence.get("inputs"), list) or not evidence["inputs"]:
            raise ValueError("derived numeric value requires method and inputs")
    elif kind == "explicit_toy_assumption":
        if evidence.get("literature_backed") is not False or not isinstance(evidence.get("rationale"), str) or not evidence["rationale"]:
            raise ValueError("toy assumption requires non-literature label and rationale")
    else:
        raise ValueError("unsupported numeric evidence class")
    return {"value": value, "evidence": copy.deepcopy(evidence), "synthetic": True, "patient_fact": False}
