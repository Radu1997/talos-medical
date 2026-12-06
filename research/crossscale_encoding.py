"""Pure, research-only cross-scale linkage for existing FHIR bundles.

The encoder copies its input, adds one explicitly synthetic tumor Specimen per
single-patient bundle, and links only existing, identifiable resources.  It does
not infer molecular effects, create result Observations, validate profiles, or
claim MII conformance.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import re
from typing import Any
import uuid

from onkorag.fhir.profiles import LOINC, role_of


ENCODER_ID = "onkorag-crossscale-encoding-v1"
DERIVATIVE_TAG_SYSTEM = "urn:onkorag:crossscale-derivative"
DERIVATIVE_EXTENSION = "urn:onkorag:StructureDefinition/crossscale-derivative"
DERIVATIVE_TAGS = (
    ("synthetic", "Synthetic derivative resource"),
    ("model-derived", "Model-derived research linkage"),
)
NEW_RESOURCE_TAGS = DERIVATIVE_TAGS + (
    ("not-observed", "Model-derived resource; no patient observation claimed"),
)


def _sha256(value: Any) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _resource_entries(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    entries = bundle.get("entry", [])
    if not isinstance(entries, list):
        return []
    return [
        entry
        for entry in entries
        if isinstance(entry, dict) and isinstance(entry.get("resource"), dict)
    ]


def _target_reference(entry: dict[str, Any]) -> str:
    full_url = entry.get("fullUrl")
    if isinstance(full_url, str) and full_url:
        return full_url
    resource = entry["resource"]
    resource_type = resource.get("resourceType", "Resource")
    resource_id = resource.get("id")
    return f"{resource_type}/{resource_id}" if resource_id else resource_type


def _resource_key(entry: dict[str, Any], position: int) -> str:
    resource = entry["resource"]
    return str(
        entry.get("fullUrl")
        or (
            f"{resource.get('resourceType')}/{resource.get('id')}"
            if resource.get("id")
            else f"entry[{position}]"
        )
    )


def _build_reference_index(
    entries: list[dict[str, Any]],
) -> dict[str, dict[str, Any] | None]:
    """Map fullUrl and relative references to entries; None means ambiguous."""

    index: dict[str, dict[str, Any] | None] = {}
    for entry in entries:
        resource = entry["resource"]
        aliases = [_target_reference(entry)]
        resource_id = resource.get("id")
        if resource_id:
            aliases.append(f"{resource.get('resourceType')}/{resource_id}")
        for alias in aliases:
            if not isinstance(alias, str) or not alias:
                continue
            previous = index.get(alias, ...)
            index[alias] = entry if previous is ... or previous is entry else None
    return index


def _resolve_reference(
    reference: Any, index: dict[str, dict[str, Any] | None]
) -> dict[str, Any] | None:
    if not isinstance(reference, dict):
        return None
    value = reference.get("reference")
    return index.get(value) if isinstance(value, str) else None


def _reference_matches(
    reference: Any,
    target: dict[str, Any],
    index: dict[str, dict[str, Any] | None],
) -> bool:
    if not isinstance(reference, dict):
        return False
    value = reference.get("reference")
    return _resolve_reference(reference, index) is target or value == _target_reference(
        target
    )


def _append_reference(
    resource: dict[str, Any],
    field: str,
    target: dict[str, Any],
    index: dict[str, dict[str, Any] | None],
) -> bool:
    references = resource.get(field)
    if references is None:
        references = []
        resource[field] = references
    if not isinstance(references, list):
        return False
    if any(_reference_matches(item, target, index) for item in references):
        return False
    references.append({"reference": _target_reference(target)})
    return True


def _label_resource(
    resource: dict[str, Any],
    labeled: set[int],
    audit: dict[str, Any],
    *,
    new_resource: bool = False,
) -> None:
    meta = resource.setdefault("meta", {})
    if not isinstance(meta, dict):
        return
    tags = meta.setdefault("tag", [])
    if not isinstance(tags, list):
        return
    required_tags = NEW_RESOURCE_TAGS if new_resource else DERIVATIVE_TAGS
    for code, display in required_tags:
        if not any(
            isinstance(tag, dict)
            and tag.get("system") == DERIVATIVE_TAG_SYSTEM
            and tag.get("code") == code
            for tag in tags
        ):
            tags.append(
                {"system": DERIVATIVE_TAG_SYSTEM, "code": code, "display": display}
            )
    if id(resource) not in labeled:
        labeled.add(id(resource))
        audit["counts"]["resources_labeled"] += 1


def _unresolved(
    audit: dict[str, Any],
    reason: str,
    resource: dict[str, Any] | None = None,
    **details: Any,
) -> None:
    item: dict[str, Any] = {"reason": reason}
    if resource is not None:
        item["resourceType"] = resource.get("resourceType")
        if resource.get("id") is not None:
            item["resourceId"] = resource.get("id")
    item.update(details)
    audit["unresolved"].append(item)


def _patient_matches(
    resource: dict[str, Any],
    patient_entry: dict[str, Any],
    index: dict[str, dict[str, Any] | None],
) -> bool:
    for field in ("subject", "patient"):
        reference = resource.get(field)
        if isinstance(reference, dict):
            return _reference_matches(reference, patient_entry, index)
    return False


def _ensure_specimen(
    resource: dict[str, Any],
    specimen_entry: dict[str, Any],
    index: dict[str, dict[str, Any] | None],
) -> str:
    existing = resource.get("specimen")
    if existing is not None:
        return (
            "present"
            if _reference_matches(existing, specimen_entry, index)
            else "occupied"
        )
    resource["specimen"] = {"reference": _target_reference(specimen_entry)}
    return "added"


def _coding_values(container: Any) -> list[tuple[str | None, str | None]]:
    if not isinstance(container, dict):
        return []
    values = []
    for coding in container.get("coding", []):
        if isinstance(coding, dict):
            values.append((coding.get("system"), coding.get("code")))
    return values


def _report_text(report: dict[str, Any]) -> str:
    chunks: list[str] = []
    for field in ("category", "code"):
        value = report.get(field)
        containers = value if isinstance(value, list) else [value]
        for container in containers:
            if not isinstance(container, dict):
                continue
            for key in ("text",):
                if isinstance(container.get(key), str):
                    chunks.append(container[key])
            for coding in container.get("coding", []):
                if isinstance(coding, dict):
                    for key in ("code", "display"):
                        if isinstance(coding.get(key), str):
                            chunks.append(coding[key])
    return " ".join(chunks).lower()


def _is_pathology_report(report: dict[str, Any]) -> bool:
    return role_of(report) == "patho_report" or bool(
        re.search(
            r"\b(pathology|pathological|histopathology|cytopathology)\b",
            _report_text(report),
        )
    )


def _is_genomic_report(report: dict[str, Any]) -> bool:
    return bool(
        re.search(
            r"\b(genomic|genomics|genetic|molecular|sequencing|variant|mtb)\b",
            _report_text(report),
        )
    )


def _component_value(component: dict[str, Any]) -> str | None:
    for field in ("valueString", "valueCode"):
        value = component.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    concept = component.get("valueCodeableConcept")
    if isinstance(concept, dict):
        if isinstance(concept.get("text"), str):
            return concept["text"].strip()
        for _, code in _coding_values(concept):
            if isinstance(code, str) and code.strip():
                return code.strip()
    return None


def _explicit_gene(resource: dict[str, Any]) -> str | None:
    for component in resource.get("component", []):
        if not isinstance(component, dict):
            continue
        if any(
            system == "http://loinc.org" and code == LOINC["gene"]
            for system, code in _coding_values(component.get("code"))
        ):
            value = _component_value(component)
            if value:
                return value
    for extension in resource.get("extension", []):
        if not isinstance(extension, dict):
            continue
        url = extension.get("url", "")
        if url == "urn:onkorag:gene" or url.endswith(("/gene", ":gene")):
            for field in ("valueString", "valueCode"):
                value = extension.get(field)
                if isinstance(value, str) and value.strip():
                    return value.strip()
    for system, code in _coding_values(resource.get("code")):
        if code and (
            system in {"urn:cbioportal:gene", "urn:onkorag:gene"}
            or (isinstance(system, str) and system.endswith(("/gene", ":gene")))
        ):
            return code.strip()
    return None


def _variant_gene(
    observation_entry: dict[str, Any],
    index: dict[str, dict[str, Any] | None],
) -> str | None:
    observation = observation_entry["resource"]
    explicit = _explicit_gene(observation)
    if explicit:
        return explicit
    sequence_genes = {
        gene
        for reference in observation.get("derivedFrom", [])
        if isinstance(reference, dict)
        for sequence_entry in [_resolve_reference(reference, index)]
        if sequence_entry is not None
        and sequence_entry["resource"].get("resourceType") == "MolecularSequence"
        for gene in [_explicit_gene(sequence_entry["resource"])]
        if gene
    }
    if len(sequence_genes) == 1:
        return next(iter(sequence_genes))
    value = observation.get("valueString")
    if isinstance(value, str):
        match = re.match(r"^\s*([A-Za-z0-9]+)\s+(?:p|c)\.", value)
        if match:
            return match.group(1)
    return None


def _is_protein(observation: dict[str, Any]) -> bool:
    return role_of(observation) == "protein"


def _is_variant(
    observation_entry: dict[str, Any],
    index: dict[str, dict[str, Any] | None],
) -> bool:
    observation = observation_entry["resource"]
    role = role_of(observation)
    if role == "protein":
        return False
    if role == "variant" or any(
        system == "http://loinc.org" and code == LOINC["variant"]
        for system, code in _coding_values(observation.get("code"))
    ):
        return True
    text = str(observation.get("code", {}).get("text", "")).lower()
    if "variant" not in text:
        return False
    return any(
        (target := _resolve_reference(reference, index)) is not None
        and target["resource"].get("resourceType") == "MolecularSequence"
        for reference in observation.get("derivedFrom", [])
    )


def _observation_components(observation: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for component in observation.get("component", []):
        if not isinstance(component, dict):
            continue
        for system, code in _coding_values(component.get("code")):
            value = _component_value(component)
            if system == "http://loinc.org" and code and value is not None:
                result[code] = value
    return result


def _normal_chromosome(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    return value[3:] if value.startswith("chr") else value


def _integer(value: Any) -> int | None:
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return None


def _sequence_contains_variant(
    sequence: dict[str, Any], observation: dict[str, Any]
) -> bool:
    components = _observation_components(observation)
    observation_start = _integer(components.get(LOINC["start"]))
    if observation_start is None:
        return False
    observation_gene = _explicit_gene(observation)
    sequence_gene = _explicit_gene(sequence)
    if observation_gene and sequence_gene and observation_gene != sequence_gene:
        return False
    observation_chrom = _normal_chromosome(components.get(LOINC["chrom"]))
    sequence_chrom = _normal_chromosome(
        sequence.get("referenceSeq", {}).get("chromosome", {}).get("text")
    )
    if (
        observation_chrom
        and sequence_chrom
        and observation_chrom != sequence_chrom
    ):
        return False
    for variant in sequence.get("variant", []):
        if not isinstance(variant, dict):
            continue
        sequence_start = _integer(variant.get("start"))
        if sequence_start is None:
            continue
        expected_start = (
            sequence_start + 1 if sequence.get("coordinateSystem") == 0 else sequence_start
        )
        if observation_start != expected_start:
            continue
        if components.get(LOINC["ref"]) and variant.get("referenceAllele"):
            if components[LOINC["ref"]] != variant["referenceAllele"]:
                continue
        if components.get(LOINC["alt"]) and variant.get("observedAllele"):
            if components[LOINC["alt"]] != variant["observedAllele"]:
                continue
        return True
    return False


def _generated_specimen(
    entries: list[dict[str, Any]],
    patient_entry: dict[str, Any],
    index: dict[str, dict[str, Any] | None],
) -> dict[str, Any] | None:
    for entry in entries:
        resource = entry["resource"]
        if resource.get("resourceType") != "Specimen" or not _patient_matches(
            resource, patient_entry, index
        ):
            continue
        if any(
            isinstance(extension, dict)
            and extension.get("url") == DERIVATIVE_EXTENSION
            and extension.get("valueString") == ENCODER_ID
            for extension in resource.get("extension", [])
        ):
            return entry
    return None


def _new_specimen(
    bundle: dict[str, Any],
    patient_entry: dict[str, Any],
    entries: list[dict[str, Any]],
) -> dict[str, Any]:
    patient = patient_entry["resource"]
    patient_reference = _target_reference(patient_entry)
    safe_patient_id = re.sub(r"[^A-Za-z0-9.-]", "-", str(patient.get("id", "patient")))
    specimen_id = f"synthetic-tumor-{safe_patient_id}"[:64]
    existing_ids = {
        entry["resource"].get("id")
        for entry in entries
        if entry["resource"].get("resourceType") == "Specimen"
    }
    if specimen_id in existing_ids:
        digest = hashlib.sha256(patient_reference.encode("utf-8")).hexdigest()[:24]
        specimen_id = f"synthetic-tumor-{digest}"
    full_url = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'urn:onkorag:crossscale-specimen:' + patient_reference)}"
    entry = {
        "fullUrl": full_url,
        "resource": {
            "resourceType": "Specimen",
            "id": specimen_id,
            "extension": [{"url": DERIVATIVE_EXTENSION, "valueString": ENCODER_ID}],
            "status": "available",
            "type": {"text": "Synthetic tumor specimen (model-derived research linkage)"},
            "subject": {"reference": patient_reference},
            "note": [
                {
                    "text": (
                        "Synthetic model-derived specimen for structural research linkage; "
                        "no physical specimen, assay, or molecular effect is asserted."
                    )
                }
            ],
        },
    }
    bundle["entry"].append(entry)
    entries.append(entry)
    return entry


def _empty_audit(bundle: dict[str, Any], entries: list[dict[str, Any]]) -> dict[str, Any]:
    source_sha256 = _sha256(bundle)
    derivative_digest = hashlib.sha256(
        f"{ENCODER_ID}:{source_sha256}".encode("ascii")
    ).hexdigest()
    return {
        "encoder": ENCODER_ID,
        "derivative_id": f"urn:onkorag:derivative:crossscale:{derivative_digest}",
        "source_sha256": source_sha256,
        "source_bundle_sha256": source_sha256,
        "source_resource_sha256": {
            _resource_key(entry, position): _sha256(entry["resource"])
            for position, entry in enumerate(entries)
        },
        "counts": {
            "bundles_processed": 1,
            "original_resources": len(entries),
            "derivative_resources": len(entries),
            "resources_labeled": 0,
            "specimens_created": 0,
            "specimens_reused": 0,
            "observation_specimen_links_added": 0,
            "pathology_reports_processed": 0,
            "pathology_report_specimen_links_added": 0,
            "pathology_result_references_preserved": 0,
            "genomic_reports_processed": 0,
            "genomic_result_references_added": 0,
            "variant_sequence_links_existing": 0,
            "variant_sequence_links_added": 0,
            "protein_variant_links_added": 0,
        },
        "unresolved": [],
    }


def encode_crossscale_derivatives(
    bundle: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return ``(derivative_bundle, audit)`` without mutating ``bundle``.

    Existing references and values are retained.  New sequence links require an
    actual variant Observation and an explicit pointer or coordinate/allele match.
    Protein-to-variant links require exact gene-symbol equality.  Pathology report
    results are never invented; genomic reports may acquire existing variant
    Observations only when their report context is identifiable.
    """

    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        raise ValueError("cross-scale encoding requires a FHIR Bundle object")

    derivative = deepcopy(bundle)
    entries = _resource_entries(derivative)
    audit = _empty_audit(bundle, entries)
    labeled: set[int] = set()
    _label_resource(derivative, labeled, audit)
    audit["counts"]["derivative_bundles_labeled"] = 1

    patients = [
        entry
        for entry in entries
        if entry["resource"].get("resourceType") == "Patient"
    ]
    if len(patients) != 1:
        _unresolved(
            audit,
            "patient_not_uniquely_identifiable",
            patient_count=len(patients),
        )
        audit["derivative_bundle_sha256"] = _sha256(derivative)
        return derivative, audit

    patient_entry = patients[0]
    index = _build_reference_index(entries)
    specimen_entry = _generated_specimen(entries, patient_entry, index)
    if specimen_entry is None:
        specimen_entry = _new_specimen(derivative, patient_entry, entries)
        audit["counts"]["specimens_created"] = 1
    else:
        audit["counts"]["specimens_reused"] = 1
    _label_resource(specimen_entry["resource"], labeled, audit, new_resource=True)
    index = _build_reference_index(entries)
    audit["counts"]["derivative_resources"] = len(entries)

    observations = [
        entry
        for entry in entries
        if entry["resource"].get("resourceType") == "Observation"
    ]
    variants = [
        entry
        for entry in observations
        if _is_variant(entry, index)
        and _patient_matches(entry["resource"], patient_entry, index)
    ]
    proteins = [
        entry
        for entry in observations
        if _is_protein(entry["resource"])
        and _patient_matches(entry["resource"], patient_entry, index)
    ]
    sequences = [
        entry
        for entry in entries
        if entry["resource"].get("resourceType") == "MolecularSequence"
        and _patient_matches(entry["resource"], patient_entry, index)
    ]

    def link_observation_specimen(entry: dict[str, Any]) -> None:
        observation = entry["resource"]
        outcome = _ensure_specimen(observation, specimen_entry, index)
        if outcome == "added":
            audit["counts"]["observation_specimen_links_added"] += 1
            _label_resource(observation, labeled, audit)
        elif outcome == "occupied":
            _unresolved(audit, "existing_specimen_reference_retained", observation)

    for variant_entry in variants:
        variant = variant_entry["resource"]
        link_observation_specimen(variant_entry)
        existing_sequences = [
            target
            for reference in variant.get("derivedFrom", [])
            if (target := _resolve_reference(reference, index)) is not None
            and target["resource"].get("resourceType") == "MolecularSequence"
        ]
        if existing_sequences:
            audit["counts"]["variant_sequence_links_existing"] += 1
            continue
        candidates = []
        for sequence_entry in sequences:
            sequence = sequence_entry["resource"]
            pointed = any(
                _reference_matches(pointer.get("variantPointer"), variant_entry, index)
                for pointer in sequence.get("variant", [])
                if isinstance(pointer, dict)
            )
            if pointed or _sequence_contains_variant(sequence, variant):
                candidates.append(sequence_entry)
        if len(candidates) == 1:
            if _append_reference(variant, "derivedFrom", candidates[0], index):
                audit["counts"]["variant_sequence_links_added"] += 1
                _label_resource(variant, labeled, audit)
        elif candidates:
            _unresolved(
                audit,
                "ambiguous_molecular_sequence_match",
                variant,
                candidate_count=len(candidates),
            )
        else:
            _unresolved(audit, "no_matching_molecular_sequence", variant)

    for protein_entry in proteins:
        protein = protein_entry["resource"]
        link_observation_specimen(protein_entry)
        gene = _explicit_gene(protein)
        if not gene:
            _unresolved(audit, "protein_gene_not_identifiable", protein)
            continue
        matching_variants = [
            variant_entry
            for variant_entry in variants
            if _variant_gene(variant_entry, index) == gene
        ]
        if not matching_variants:
            _unresolved(
                audit, "no_exact_gene_variant_match", protein, gene=gene
            )
            continue
        for variant_entry in matching_variants:
            if _append_reference(protein, "derivedFrom", variant_entry, index):
                audit["counts"]["protein_variant_links_added"] += 1
                _label_resource(protein, labeled, audit)

    reports = [
        entry
        for entry in entries
        if entry["resource"].get("resourceType") == "DiagnosticReport"
        and _patient_matches(entry["resource"], patient_entry, index)
    ]
    for report_entry in reports:
        report = report_entry["resource"]
        if not _is_pathology_report(report):
            continue
        audit["counts"]["pathology_reports_processed"] += 1
        if "specimen" in report and not isinstance(report["specimen"], list):
            _unresolved(audit, "pathology_specimen_list_invalid", report)
        elif _append_reference(report, "specimen", specimen_entry, index):
            audit["counts"]["pathology_report_specimen_links_added"] += 1
            _label_resource(report, labeled, audit)
        results = report.get("result", [])
        if not isinstance(results, list):
            _unresolved(audit, "pathology_result_list_invalid", report)
            continue
        audit["counts"]["pathology_result_references_preserved"] += len(results)
        for reference in results:
            target = _resolve_reference(reference, index)
            if target is None:
                _unresolved(audit, "pathology_result_target_unresolved", report)
            elif target["resource"].get("resourceType") == "Observation":
                link_observation_specimen(target)

    genomic_reports = [
        entry for entry in reports if _is_genomic_report(entry["resource"])
    ]
    for report_entry in genomic_reports:
        report = report_entry["resource"]
        audit["counts"]["genomic_reports_processed"] += 1
        results = report.get("result", [])
        if not isinstance(results, list):
            _unresolved(audit, "genomic_result_list_invalid", report)
            continue
        existing_variant_results = [
            target
            for reference in results
            if (target := _resolve_reference(reference, index)) in variants
        ]
        report_gene = _explicit_gene(report)
        report_date = report.get("effectiveDateTime")
        candidates = [
            variant_entry
            for variant_entry in variants
            if variant_entry not in existing_variant_results
        ]
        if report_gene:
            candidates = [
                variant_entry
                for variant_entry in candidates
                if _variant_gene(variant_entry, index) == report_gene
            ]
        if len(genomic_reports) > 1:
            if report_date:
                candidates = [
                    variant_entry
                    for variant_entry in candidates
                    if variant_entry["resource"].get("effectiveDateTime") == report_date
                ]
            if not report_gene and not report_date:
                _unresolved(audit, "genomic_report_context_ambiguous", report)
                continue
        for variant_entry in candidates:
            if _append_reference(report, "result", variant_entry, index):
                audit["counts"]["genomic_result_references_added"] += 1
                _label_resource(report, labeled, audit)
        if not candidates and not existing_variant_results:
            _unresolved(audit, "no_identifiable_genomic_results", report)

    audit["derivative_bundle_sha256"] = _sha256(derivative)
    return derivative, audit


__all__ = ["encode_crossscale_derivatives"]
