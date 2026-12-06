"""Field-specific evidence provenance and claim-support gates for RAG outputs."""

from __future__ import annotations

import re
from dataclasses import asdict, is_dataclass


THERAPY_PREFIXES = ("therapy.", "CarePlan.activity[")
RECOMMENDATION_FIELDS = {
    "therapy.recommendation",
    "therapy.regimen",
    "therapy.medication",
    "therapy.dose",
    "therapy.schedule",
    "therapy.priority",
    "therapy.evidence",
    "therapy.rationale",
}
ALLOWED_GENERAL = {"patient_fhir", "guideline", "clinical_study", "public_reference"}


def _get(item, key, default=None):
    if isinstance(item, dict):
        return item.get(key, default)
    if is_dataclass(item):
        return getattr(item, key, default)
    return default


def _norm(text):
    return re.sub(r"\s+", " ", str(text or "")).strip().casefold()


def _value_text(value):
    if isinstance(value, (dict, list)):
        import json

        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def build_source_index(chunks=(), patient_resources=()):
    """Build authoritative source metadata; model-supplied provenance is never trusted."""
    sources = {}
    for chunk in chunks:
        sources[str(_get(chunk, "id"))] = {
            "source_id": str(_get(chunk, "id")),
            "text": str(_get(chunk, "text", "")),
            "source": _get(chunk, "source", ""),
            "source_type": _get(chunk, "source_type", "literature"),
            "source_date": _get(chunk, "publication_date"),
            "entity": _get(chunk, "entity", "*"),
            "histology": list(_get(chunk, "histology", ()) or ()),
            "stages": list(_get(chunk, "stages", ()) or ()),
            "biomarkers": list(_get(chunk, "biomarkers", ()) or ()),
            "population_match": _get(chunk, "population_match", "unknown"),
            "evidence_level": _get(chunk, "evidence_level"),
        }
    for resource in patient_resources:
        rid = resource.get("id")
        if not rid:
            continue
        source_id = f"FHIR/{resource.get('resourceType', 'Resource')}/{rid}"
        # Serialize one resource as the exact evidence passage so the cite can be checked.
        import json

        sources[source_id] = {
            "source_id": source_id,
            "text": json.dumps(resource, ensure_ascii=False, sort_keys=True),
            "source": source_id,
            "source_type": "patient_fhir",
            "source_date": resource.get("effectiveDateTime") or resource.get("issued") or "unknown",
            "entity": "*",
            "histology": [],
            "stages": [],
            "biomarkers": [],
            "population_match": "exact_patient",
            "evidence_level": "patient_record",
        }
    return sources


def validate_field_evidence(
    field,
    value,
    citations,
    source_index,
    *,
    clinical_reviewed=False,
    patient_context=None,
    support_scorer=None,
    min_support=0.8,
):
    """Validate exact passages and field-specific source rules.

    Returns a structured decision. A treatment claim remains blocked until an explicit
    clinician review flag is supplied, even when a guideline passage is found.
    """
    result = {"accepted": False, "field": field, "reason": None, "evidence": [], "review_required": False}
    if not isinstance(value, (str, int, float, bool, dict, list)) or value is None:
        result["reason"] = "empty_or_invalid_value"
        return result
    if not isinstance(citations, list) or not citations:
        result["reason"] = "no_citations"
        return result
    treatment = field.startswith(THERAPY_PREFIXES)
    result["review_required"] = treatment
    for citation in citations:
        if not isinstance(citation, dict):
            result["reason"] = "citation_must_include_exact_passage_and_provenance"
            return result
        sid = citation.get("source_id")
        source = source_index.get(sid)
        if not source:
            result["reason"] = "unknown_source_id"
            return result
        passage = citation.get("exact_passage")
        if not isinstance(passage, str) or not passage.strip() or _norm(passage) not in _norm(source["text"]):
            result["reason"] = "passage_not_found_verbatim_in_source"
            return result
        required = ("source_type", "source_date", "patient_population_match", "rationale")
        if any(not isinstance(citation.get(k), str) or not citation[k].strip() for k in required):
            result["reason"] = "incomplete_field_provenance"
            return result
        if citation["source_type"] != source["source_type"]:
            result["reason"] = "source_type_mismatch"
            return result
        if citation["source_date"] != str(source["source_date"] or "unknown"):
            result["reason"] = "source_date_mismatch"
            return result
        source_type = source["source_type"]
        if source_type in {"synthetic_training_patient", "observed_treatment"}:
            result["reason"] = "analogue_or_received_treatment_cannot_support_patient_specific_claim"
            return result
        if treatment and source_type not in {"guideline", "clinical_study", "patient_fhir"}:
            result["reason"] = "source_type_not_allowed_for_treatment"
            return result
        if not treatment and source_type not in ALLOWED_GENERAL:
            result["reason"] = "source_type_not_allowed_for_field"
            return result
        stated_match = citation["patient_population_match"]
        authoritative_match = source["population_match"]
        if stated_match != authoritative_match:
            result["reason"] = "population_match_mismatch"
            return result
        if patient_context and source_type != "patient_fhir":
            entity = patient_context.get("entity")
            if source.get("entity") not in (None, "*", entity):
                result["reason"] = "tumor_entity_mismatch"
                return result
            histology = patient_context.get("histology")
            if source.get("histology") and histology and histology not in source["histology"]:
                result["reason"] = "histology_mismatch"
                return result
            biomarker_set = set(patient_context.get("biomarkers", ()))
            if source.get("biomarkers") and not biomarker_set.intersection(source["biomarkers"]):
                result["reason"] = "biomarker_mismatch"
                return result
        claim = citation.get("claim")
        if not isinstance(claim, str) or not claim.strip():
            claim = value if isinstance(value, str) else str(value)
        if source_type == "patient_fhir":
            # Direct patient facts must match the quoted resource literally.
            if _norm(_value_text(value)) not in _norm(passage):
                result["reason"] = "value_not_present_in_patient_record_passage"
                return result
            support = {"status": "exact_patient_value", "score": 1.0}
        elif support_scorer is None:
            result["reason"] = "semantic_support_scorer_not_configured"
            return result
        else:
            support = support_scorer(claim, passage)
            score = support.get("score") if isinstance(support, dict) else support
            if (
                not isinstance(score, (float, int))
                or not 0 <= score <= 1
                or (isinstance(support, dict) and support.get("status") not in (None, "scored"))
                or score < min_support
            ):
                result["reason"] = "source_passage_does_not_support_claim"
                return result
        result["evidence"].append(
            {
                "source_id": sid,
                "source_type": source_type,
                "source_date": citation["source_date"],
                "exact_passage": passage,
                "patient_population_match": authoritative_match,
                "rationale": citation["rationale"],
                "support_assessment": support,
                "source": source["source"],
                "evidence_level": source.get("evidence_level"),
            }
        )
    if treatment and not clinical_reviewed:
        result["reason"] = "clinician_review_required"
        return result
    result.update(accepted=True, reason="validated_exact_source_passage")
    return result


def retrieval_report(retriever, queries):
    """Separate retrieval quality report from answer quality; each query has relevant IDs."""
    from onkorag.rag.retriever import retrieval_metrics

    per_query = []
    for item in queries:
        ranked = [
            chunk.id
            for chunk, _ in retriever.search(item["query"], k=item.get("k", 10), context=item.get("context"))
        ]
        per_query.append(
            {
                "query_id": item.get("id"),
                "retrieved_ids": ranked,
                "metrics": retrieval_metrics(ranked, item.get("relevant_ids", [])),
            }
        )
    usable = [x["metrics"] for x in per_query if x["metrics"].get("mrr") is not None]
    averaged = {key: sum(m[key] for m in usable) / len(usable) for key in usable[0]} if usable else {}
    return {"per_query": per_query, "macro_average": averaged, "evaluated_queries": len(usable)}
