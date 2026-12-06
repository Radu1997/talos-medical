"""Proposal-only structural therapy branches derived from an existing CarePlan.

The public API is :func:`generate_therapy_proposals`.  It is deterministic and
pure: inputs are never mutated, no files or network are accessed, and no clock
or random identifier source is used.  Seven independent draft/proposal
CarePlans are returned for OP, ST, systemic, and their non-empty combinations.

The generated RequestGroups are deliberately *base FHIR R4* discussion
structures.  In particular, the MII MTB 2026.0.1 combination profile permits
MedicationRequest children and prohibits nested actions, so the general OP/ST
and mixed-modality groups here do not declare that profile.  The MII sidecar is
produced and checked with ``mtb_careplan_contract``; that is a field-coverage
and minimum-element audit, not full FHIR, MII, terminology, or clinical
validation.
"""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from hashlib import sha256
import json
from math import isfinite
from typing import Any
from urllib.parse import urlsplit

from onkorag.fhir.mtb_careplan_contract import (
    PROFILE_URL,
    make_envelope,
    validate_envelope,
)


THERAPY_BRANCHES: tuple[tuple[str, ...], ...] = (
    ("OP",),
    ("ST",),
    ("systemic",),
    ("OP", "ST"),
    ("OP", "systemic"),
    ("ST", "systemic"),
    ("OP", "ST", "systemic"),
)
NCI_GENERAL_CONTEXT_URL = "https://www.cancer.gov/about-cancer/treatment/types"
_CATEGORY_SYSTEM = (
    "https://www.medizininformatik-initiative.de/fhir/ext/modul-onko/"
    "CodeSystem/mii-cs-onko-therapieplanung-typ"
)
_SELECTION_CODES = {"any", "all", "all-or-none", "exactly-one", "at-most-one", "one-or-more"}


def _entries(bundle: Mapping[str, Any] | None) -> list[Mapping[str, Any]]:
    if bundle is None:
        return []
    if not isinstance(bundle, Mapping):
        raise ValueError("source_bundle must be a FHIR Bundle mapping")
    return [
        entry["resource"]
        for entry in bundle.get("entry", [])
        if isinstance(entry, Mapping) and isinstance(entry.get("resource"), Mapping)
    ]


def _source_indexes(
    source_careplan: Mapping[str, Any],
    source_bundle: Mapping[str, Any] | None,
) -> tuple[dict[str, Mapping[str, Any]], dict[tuple[str, str], Mapping[str, Any]]]:
    contained = {
        str(resource["id"]): resource
        for resource in source_careplan.get("contained", [])
        if isinstance(resource, Mapping) and resource.get("id")
    }
    external = {
        (str(resource.get("resourceType")), str(resource["id"])): resource
        for resource in _entries(source_bundle)
        if resource.get("id") and resource.get("resourceType")
    }
    return contained, external


def _resolve(
    reference: Any,
    contained: dict[str, Mapping[str, Any]],
    external: dict[tuple[str, str], Mapping[str, Any]],
) -> Mapping[str, Any] | None:
    if not isinstance(reference, str) or not reference:
        return None
    if reference.startswith("#"):
        return contained.get(reference[1:])
    parts = reference.rstrip("/").split("/")
    if len(parts) >= 2:
        return external.get((parts[-2], parts[-1]))
    return None


def _linked_medication_requests(
    source_careplan: Mapping[str, Any],
    source_bundle: Mapping[str, Any] | None,
) -> list[tuple[str, Mapping[str, Any]]]:
    """Return only requests reachable from source CarePlan.activity links."""
    contained, external = _source_indexes(source_careplan, source_bundle)
    found: list[tuple[str, Mapping[str, Any]]] = []
    visited: set[tuple[str, str]] = set()

    def visit(reference: str) -> None:
        resource = _resolve(reference, contained, external)
        if resource is None:
            return
        resource_type = str(resource.get("resourceType"))
        resource_id = str(resource.get("id", ""))
        identity = (resource_type, resource_id)
        if identity in visited:
            return
        visited.add(identity)
        if resource_type == "MedicationRequest":
            found.append((reference, resource))
            return
        if resource_type != "RequestGroup":
            return

        def visit_actions(actions: Any) -> None:
            if not isinstance(actions, list):
                return
            for action in actions:
                if not isinstance(action, Mapping):
                    continue
                child_reference = action.get("resource", {}).get("reference") \
                    if isinstance(action.get("resource"), Mapping) else None
                if isinstance(child_reference, str):
                    visit(child_reference)
                visit_actions(action.get("action"))

        visit_actions(resource.get("action"))

    activities = source_careplan.get("activity", [])
    if isinstance(activities, list):
        for activity in activities:
            if not isinstance(activity, Mapping):
                continue
            activity_reference = activity.get("reference", {})
            if isinstance(activity_reference, Mapping):
                reference = activity_reference.get("reference")
                if isinstance(reference, str):
                    visit(reference)
    return found


def _canonical_sha256(value: Any) -> str:
    body = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return sha256(body).hexdigest()


def _has_coded_medication(request: Mapping[str, Any]) -> bool:
    """Require source-supplied CodeableConcept content; never derive a Coding.

    The active synthetic cohort uses exact ``medicationCodeableConcept.text``
    without a terminology coding.  That text is reusable source data, not a
    model-inferred code, and is copied verbatim without normalization.
    """
    concept = request.get("medicationCodeableConcept")
    if not isinstance(concept, Mapping):
        return False
    coding = concept.get("coding")
    has_coding = isinstance(coding, list) and any(
        isinstance(row, Mapping) and isinstance(row.get("code"), str) and bool(row.get("code"))
        for row in coding
    )
    text = concept.get("text")
    return has_coding or (isinstance(text, str) and bool(text.strip()))


def _select_source_medication(
    source_careplan: Mapping[str, Any],
    source_bundle: Mapping[str, Any] | None,
) -> tuple[tuple[str, Mapping[str, Any]] | None, str]:
    linked = _linked_medication_requests(source_careplan, source_bundle)
    if not linked:
        return None, "no_linked_medication_request"
    if len(linked) != 1:
        return None, "multiple_linked_medication_requests_are_not_a_unique_reuse_source"
    reference, request = linked[0]
    if request.get("status") != "draft" or request.get("intent") != "proposal":
        return None, "linked_medication_request_is_not_draft_proposal"
    if not _has_coded_medication(request):
        return None, "linked_medication_proposal_lacks_coded_or_text_medication"
    return (reference, request), "single_draft_proposal_with_source_medication_unambiguously_linked"


def _service_placeholder(modality: str, subject: Mapping[str, Any]) -> dict[str, Any]:
    labels = {
        "OP": "Surgery (OP)",
        "ST": "Radiotherapy (ST)",
        "systemic": "Systemic therapy; medication, dose, and schedule not assessable",
    }
    return {
        "resourceType": "ServiceRequest",
        "id": modality.lower() + "-discussion",
        "status": "draft",
        "intent": "proposal",
        "doNotPerform": True,
        "code": {"text": labels[modality] + " — multidisciplinary discussion placeholder"},
        "subject": deepcopy(subject),
        "note": [{
            "text": (
                "Structural discussion placeholder only; not a clinical order. "
                "No patient-specific eligibility, procedure, drug, dose, schedule, "
                "consent, outcome, or clinical review is asserted."
            )
        }],
    }


def _medication_derivative(
    source: tuple[str, Mapping[str, Any]],
    subject: Mapping[str, Any],
) -> dict[str, Any]:
    source_reference, request = source
    source_request_sha256 = _canonical_sha256(request)
    result: dict[str, Any] = {
        "resourceType": "MedicationRequest",
        "id": "systemic-discussion",
        "meta": {"tag": [
            {"system": "urn:onkorag:provenance", "code": "synthetic"},
            {"system": "urn:onkorag:provenance", "code": "model-derived"},
            {"system": "urn:onkorag:provenance", "code": "not-observed"},
            {"system": "urn:onkorag:provenance", "code": "source-preserved-proposal"},
        ]},
        "extension": [
            {"url": "urn:onkorag:synthetic", "valueBoolean": True},
            {"url": "urn:onkorag:model-derived", "valueBoolean": True},
            {"url": "urn:onkorag:observed", "valueBoolean": False},
            {
                "url": "urn:onkorag:source-medication-request-sha256",
                "valueString": source_request_sha256,
            },
            {
                "url": "urn:onkorag:source-medication-request-reference",
                "valueString": source_reference,
            },
        ],
        "status": "draft",
        "intent": "proposal",
        # Base R4 permits this flag.  No MII MedicationRequest profile is declared.
        "doNotPerform": True,
        "medicationCodeableConcept": deepcopy(request["medicationCodeableConcept"]),
        "subject": deepcopy(subject),
        "note": [{
            "text": (
                "Source-preserved medication proposal fields only; not a new prescription, "
                "clinical recommendation, individualized dosing decision, administration "
                "record, observed event, or clinical review."
            )
        }],
    }
    if request.get("authoredOn"):
        result["authoredOn"] = deepcopy(request["authoredOn"])
    if request.get("dosageInstruction"):
        # Preserve source values verbatim; never calculate or complete them.
        result["dosageInstruction"] = deepcopy(request["dosageInstruction"])
    if source_reference.startswith("MedicationRequest/"):
        result["basedOn"] = [{"reference": source_reference}]
    return result


_TOY_METHOD = "leave_one_case_out_dataset_mode"
_TOY_FIELD_METHOD = "dataset_mode_exact_structure"
_TOY_PROVENANCE_URL = "urn:onkorag:toy-analogue-provenance"


def _valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(
        character in "0123456789abcdef" for character in value
    )


def _valid_toy_dose(value: Any) -> bool:
    if not isinstance(value, Mapping) or not set(value) <= {"value", "unit", "system", "code"}:
        return False
    number = value.get("value")
    return (
        isinstance(number, (int, float)) and not isinstance(number, bool) and isfinite(number)
        and isinstance(value.get("unit"), str) and bool(value["unit"])
        and all(isinstance(value.get(key), str) and value[key] for key in ("system", "code") if key in value)
    )


def _valid_toy_timing(value: Any) -> bool:
    # Only the simple source Timing.code.text shape is supported.  No repeat,
    # event, duration, or calendar calculation is inferred for a toy analogue.
    if not isinstance(value, Mapping) or set(value) != {"code"}:
        return False
    code = value.get("code")
    return isinstance(code, Mapping) and set(code) == {"text"} \
        and isinstance(code.get("text"), str) and bool(code["text"])


def _prepare_toy_analogue(value: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if value is None:
        return None
    if not isinstance(value, Mapping) or value.get("method") != _TOY_METHOD:
        raise ValueError("toy_analogue must use leave-one-case-out dataset mode")
    target_case_id = value.get("target_case_id")
    if not isinstance(target_case_id, str) or not target_case_id:
        raise ValueError("toy_analogue.target_case_id is required")
    result: dict[str, Any] = {"method": _TOY_METHOD, "target_case_id": target_case_id}
    required_lineage = (
        "source_case_id", "source_careplan_id", "source_medication_request_id",
        "source_case_sha256", "source_careplan_sha256", "source_medication_request_sha256",
    )
    for field in ("medication", "dose", "schedule"):
        row = value.get(field)
        if row is None:
            if field == "medication":
                raise ValueError("toy_analogue medication is required")
            result[field] = None
            continue
        if not isinstance(row, Mapping) or row.get("method") != _TOY_FIELD_METHOD:
            raise ValueError("toy analogue fields must be exact-structure dataset modes")
        lineage = row.get("lineage")
        if not isinstance(lineage, Mapping) or any(not lineage.get(key) for key in required_lineage):
            raise ValueError("toy analogue lineage requires synthetic source IDs and hashes")
        if any(not isinstance(lineage.get(key), str) for key in required_lineage):
            raise ValueError("toy analogue lineage IDs and hashes must be strings")
        if lineage["source_case_id"] == target_case_id:
            raise ValueError("toy analogue source must come from another case")
        if any(not _valid_sha256(lineage[key]) for key in required_lineage if key.endswith("sha256")):
            raise ValueError("toy analogue lineage contains an invalid SHA-256")
        count = row.get("supporting_source_count")
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("toy analogue supporting_source_count must be positive")
        field_value = row.get("value")
        valid = (
            _has_coded_medication({"medicationCodeableConcept": field_value})
            if field == "medication" else
            _valid_toy_dose(field_value) if field == "dose" else
            _valid_toy_timing(field_value)
        )
        if not valid:
            raise ValueError("toy analogue " + field + " has an unsupported value structure")
        result[field] = {
            "method": _TOY_FIELD_METHOD,
            "value": deepcopy(field_value),
            "lineage": deepcopy(dict(lineage)),
            "supporting_source_count": count,
        }
    return result


def _toy_lineage_extension(row: Mapping[str, Any]) -> dict[str, Any]:
    lineage = row["lineage"]
    nested = [
        {"url": "synthetic", "valueBoolean": True},
        {"url": "model-derived", "valueBoolean": True},
        {"url": "observed", "valueBoolean": False},
        {"url": "toy-analogue", "valueBoolean": True},
        {"url": "selection-method", "valueString": _TOY_METHOD},
        {"url": "field-method", "valueString": _TOY_FIELD_METHOD},
        {"url": "supporting-source-count", "valueInteger": row["supporting_source_count"]},
    ]
    for key in (
        "source_case_id", "source_careplan_id", "source_medication_request_id",
        "source_case_sha256", "source_careplan_sha256", "source_medication_request_sha256",
    ):
        nested.append({"url": key.replace("_", "-"), "valueString": lineage[key]})
    return {"url": _TOY_PROVENANCE_URL, "extension": nested}


def _toy_medication_derivative(
    analogue: Mapping[str, Any],
    subject: Mapping[str, Any],
) -> dict[str, Any]:
    medication = analogue["medication"]
    concept = deepcopy(medication["value"])
    concept["extension"] = list(concept.get("extension", [])) + [_toy_lineage_extension(medication)]
    lineage = medication["lineage"]
    result: dict[str, Any] = {
        "resourceType": "MedicationRequest",
        "id": "systemic-discussion",
        "meta": {"tag": [
            {"system": "urn:onkorag:provenance", "code": "synthetic"},
            {"system": "urn:onkorag:provenance", "code": "model-derived"},
            {"system": "urn:onkorag:provenance", "code": "not-observed"},
            {"system": "urn:onkorag:provenance", "code": "toy-analogue"},
        ]},
        "extension": [
            {"url": "urn:onkorag:synthetic", "valueBoolean": True},
            {"url": "urn:onkorag:model-derived", "valueBoolean": True},
            {"url": "urn:onkorag:observed", "valueBoolean": False},
            {"url": "urn:onkorag:toy-analogue", "valueBoolean": True},
            {"url": "urn:onkorag:toy-analogue-target-case-id", "valueString": analogue["target_case_id"]},
            {
                "url": "urn:onkorag:toy-analogue-source-medication-request-sha256",
                "valueString": lineage["source_medication_request_sha256"],
            },
        ],
        "status": "draft",
        "intent": "proposal",
        "doNotPerform": True,
        "medicationCodeableConcept": concept,
        "subject": deepcopy(subject),
        "note": [{
            "text": (
                "Opt-in toy analogue from other-case synthetic draft/proposal requests only. "
                "Dataset-mode medication, dose, and schedule values are descriptive research "
                "placeholders, not clinical dosing, a recommendation, an order, an observed "
                "event, or evidence of eligibility, efficacy, outcomes, consent, or review."
            )
        }],
    }
    instruction: dict[str, Any] = {}
    dose = analogue.get("dose")
    if dose is not None:
        quantity = deepcopy(dose["value"])
        quantity["extension"] = [_toy_lineage_extension(dose)]
        instruction["doseAndRate"] = [{"doseQuantity": quantity}]
    schedule = analogue.get("schedule")
    if schedule is not None:
        timing = deepcopy(schedule["value"])
        timing["extension"] = [_toy_lineage_extension(schedule)]
        instruction["timing"] = timing
    if instruction:
        result["dosageInstruction"] = [instruction]
    return result


def _request_group(
    modalities: tuple[str, ...],
    children: dict[str, Mapping[str, Any]],
    subject: Mapping[str, Any],
) -> dict[str, Any]:
    leaf_actions = []
    for modality in modalities:
        resource = children[modality]
        leaf_actions.append({
            "id": modality.lower() + "-component",
            "title": modality + " structural discussion component; not a clinical order",
            "resource": {"reference": "#" + str(resource["id"])},
        })
    return {
        "resourceType": "RequestGroup",
        "id": "discussion-group",
        "status": "draft",
        "intent": "proposal",
        "subject": deepcopy(subject),
        "code": {
            "text": (
                "+".join(modalities)
                + " synthetic multidisciplinary discussion branch; no treatment selection"
            )
        },
        "action": [{
            "id": "branch-structure",
            "title": "Proposal-only structural grouping; no sequence or schedule is specified",
            # A single branch is one alternative; combinations group all listed
            # components without asserting timing, administration, or eligibility.
            "selectionBehavior": "exactly-one" if len(modalities) == 1 else "all",
            "action": leaf_actions,
        }],
    }


def _validate_base_graph(plan: Mapping[str, Any]) -> dict[str, Any]:
    """Small structural check, intentionally not represented as full validation."""
    errors: list[str] = []
    if plan.get("resourceType") != "CarePlan":
        errors.append("careplan_resource_type")
    if plan.get("status") != "draft" or plan.get("intent") != "proposal":
        errors.append("careplan_not_draft_proposal")
    contained = plan.get("contained", [])
    ids = [str(resource.get("id")) for resource in contained if resource.get("id")]
    if len(ids) != len(set(ids)):
        errors.append("duplicate_contained_id")
    by_id = {
        str(resource["id"]): resource
        for resource in contained
        if isinstance(resource, Mapping) and resource.get("id")
    }

    def check_local(reference: Any, path: str) -> None:
        if not isinstance(reference, str) or not reference.startswith("#"):
            errors.append(path + ":not_local")
        elif reference[1:] not in by_id:
            errors.append(path + ":unresolved")

    for index, activity in enumerate(plan.get("activity", [])):
        reference = activity.get("reference", {}).get("reference", {})
        check_local(reference, f"activity[{index}]")

    def check_actions(actions: Any, path: str) -> None:
        if not isinstance(actions, list) or not actions:
            errors.append(path + ":empty")
            return
        for index, action in enumerate(actions):
            if not isinstance(action, Mapping):
                errors.append(path + ":not_object")
                continue
            resource = action.get("resource")
            children = action.get("action")
            if bool(resource) == bool(children):
                errors.append(path + f"[{index}]:resource_xor_action")
            if action.get("selectionBehavior") is not None \
                    and action.get("selectionBehavior") not in _SELECTION_CODES:
                errors.append(path + f"[{index}]:selection_behavior")
            if resource:
                check_local(resource.get("reference"), path + f"[{index}].resource")
            if children:
                check_actions(children, path + f"[{index}].action")

    for resource in contained:
        resource_type = resource.get("resourceType")
        if resource.get("status") != "draft" or resource.get("intent") != "proposal":
            errors.append(str(resource.get("id")) + ":not_draft_proposal")
        if resource_type == "RequestGroup":
            check_actions(resource.get("action"), str(resource.get("id")) + ".action")
        elif resource_type == "ServiceRequest":
            if resource.get("doNotPerform") is not True:
                errors.append(str(resource.get("id")) + ":missing_do_not_perform")
        elif resource_type == "MedicationRequest":
            if resource.get("doNotPerform") is not True or not _has_coded_medication(resource):
                errors.append(str(resource.get("id")) + ":unsafe_or_uncoded_medication")
        else:
            errors.append(str(resource.get("id")) + ":unexpected_resource_type")
    return {
        "valid": not errors,
        "errors": errors,
        "scope": "local references, action XOR, required proposal flags, and placeholder types only",
    }


def _eligibility(
    branch: str,
    documented_eligibility: Mapping[str, Any] | None,
) -> dict[str, Any]:
    record = documented_eligibility.get(branch) if isinstance(documented_eligibility, Mapping) else None
    criteria = record.get("criteria") if isinstance(record, Mapping) else None
    source_reference = record.get("source_reference") if isinstance(record, Mapping) else None
    documented = (
        isinstance(record, Mapping)
        and isinstance(record.get("eligible"), bool)
        and isinstance(criteria, list)
        and bool(criteria)
        and all(isinstance(criterion, str) and criterion for criterion in criteria)
        and isinstance(source_reference, str)
        and bool(source_reference)
    )
    result: dict[str, Any] = {
        "conditional_scenario_available": 1,
        "actually_eligible": 0,
    }
    if not documented:
        result.update({
            "assessment": "not_assessable",
            "reason": (
                "No explicit documented source eligibility assessment with criteria and "
                "source_reference was supplied for this exact branch; never inferred."
            ),
        })
        return result
    result.update({
        "assessment": "explicit_documented_source_criteria",
        "actually_eligible": 1 if record["eligible"] is True else 0,
        "criteria": deepcopy(criteria),
        "source_reference": source_reference,
    })
    return result


def _nci_context(url: str | None) -> dict[str, Any] | None:
    if url is None:
        return None
    if not isinstance(url, str):
        raise ValueError("nci_context_url must be an HTTPS public NCI URL or None")
    parsed = urlsplit(url)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not (
        hostname == "cancer.gov" or hostname.endswith(".cancer.gov")
    ):
        raise ValueError("nci_context_url must be an HTTPS public NCI cancer.gov URL")
    return {
        "url": url,
        "publisher": "National Cancer Institute",
        "scope": "general_modality_context_only",
        "individualized_rationale": False,
    }


def generate_therapy_proposals(
    source_careplan: Mapping[str, Any],
    source_bundle: Mapping[str, Any] | None = None,
    *,
    documented_eligibility: Mapping[str, Any] | None = None,
    nci_context_url: str | None = None,
    toy_analogue: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return seven independent, proposal-only structural CarePlan derivatives.

    ``toy_analogue`` is an explicitly prepared, opt-in, other-case synthetic
    dataset-mode descriptor.  It is used only for systemic-containing branches
    without one unambiguous same-case draft/proposal MedicationRequest.  Exact
    source reuse always takes precedence.  Toy analogue values are descriptive
    research placeholders, never clinical dosing or treatment recommendations.

    Actual eligibility still requires the exact branch documentation described
    by ``documented_eligibility``; neither source reuse nor analogues infer it.
    The optional NCI URL remains general modality context only.
    """
    if not isinstance(source_careplan, Mapping) \
            or source_careplan.get("resourceType") != "CarePlan":
        raise ValueError("source_careplan must be a FHIR CarePlan mapping")
    source_id = source_careplan.get("id")
    subject = source_careplan.get("subject")
    if not isinstance(source_id, str) or not source_id:
        raise ValueError("source_careplan.id is required for derivative lineage")
    if not isinstance(subject, Mapping) or not subject.get("reference"):
        raise ValueError("source_careplan.subject.reference is required")
    # Validate optional containers/citation/analogue before constructing output.
    _entries(source_bundle)
    context = _nci_context(nci_context_url)
    analogue = _prepare_toy_analogue(toy_analogue)
    source_medication, reuse_reason = _select_source_medication(source_careplan, source_bundle)
    source_careplan_sha256 = _canonical_sha256(source_careplan)
    source_request_sha256 = (
        _canonical_sha256(source_medication[1]) if source_medication is not None else None
    )

    derivatives: list[dict[str, Any]] = []
    for modalities in THERAPY_BRANCHES:
        branch = "+".join(modalities)
        slug = "-".join(modality.lower() for modality in modalities)
        digest = sha256(source_id.encode("utf-8")).hexdigest()[:12]
        branch_reused = source_medication is not None and "systemic" in modalities
        branch_toy = source_medication is None and analogue is not None and "systemic" in modalities
        plan: dict[str, Any] = {
            "resourceType": "CarePlan",
            "id": f"discussion-{slug}-{digest}",
            "meta": {
                "profile": [PROFILE_URL],
                "tag": [
                    {"system": "urn:onkorag:provenance", "code": "synthetic"},
                    {"system": "urn:onkorag:provenance", "code": "model-derived"},
                    {"system": "urn:onkorag:provenance", "code": "not-observed"},
                    {"system": "urn:onkorag:provenance", "code": "synthetic-model-derived"},
                    {"system": "urn:onkorag:provenance", "code": "multidisciplinary-discussion-branch"},
                    {"system": "urn:onkorag:provenance", "code": "not-a-clinical-order"},
                    {"system": "urn:onkorag:provenance", "code": "clinical-review-required"},
                ],
            },
            "status": "draft",
            "intent": "proposal",
            "category": [{
                "coding": [{"system": _CATEGORY_SYSTEM, "code": "praeth"}],
                "text": "Synthetic pre-therapy multidisciplinary discussion branch; not a clinical order",
            }],
            "title": branch + " — multidisciplinary discussion proposal only",
            "description": (
                "Synthetic/model-derived multidisciplinary discussion branch for " + branch + ". "
                "Not a clinical order, patient-specific recommendation, eligibility decision, "
                "consent record, outcome claim, or clinician-reviewed MTB decision."
            ),
            "subject": deepcopy(subject),
            "basedOn": [{"reference": "CarePlan/" + source_id}],
        }
        if branch_toy:
            plan["meta"]["tag"].append(
                {"system": "urn:onkorag:provenance", "code": "toy-analogue"}
            )
            plan["description"] += (
                " Contains explicitly labelled other-case synthetic toy-analogue values; "
                "these are not clinical dosing or treatment recommendations."
            )
        if source_careplan.get("created"):
            plan["created"] = deepcopy(source_careplan["created"])

        children: dict[str, Mapping[str, Any]] = {}
        for modality in modalities:
            if modality == "systemic" and source_medication is not None:
                children[modality] = _medication_derivative(source_medication, subject)
            elif modality == "systemic" and branch_toy:
                children[modality] = _toy_medication_derivative(analogue, subject)
            else:
                children[modality] = _service_placeholder(modality, subject)
        group = _request_group(modalities, children, subject)
        plan["contained"] = [group] + [deepcopy(children[modality]) for modality in modalities]
        plan["activity"] = [{"reference": {"reference": "#discussion-group"}}]

        envelope = make_envelope(plan, None)
        contract_validation = validate_envelope(envelope)
        base_validation = _validate_base_graph(plan)
        status = (
            "source_coded_proposal_reused" if branch_reused else
            "toy_analogue_approximated" if branch_toy else "not_assessable"
        )
        reason = (
            "no_unambiguous_same_case_source; other_case_synthetic_dataset_mode_applied"
            if branch_toy else
            reuse_reason if "systemic" in modalities else
            "branch_has_no_systemic_medication_component"
        )
        medication_reuse = {
            "status": status,
            "reason": reason,
            "source_reference": source_medication[0] if branch_reused else None,
            "values_origin": (
                "source_preserved_verbatim" if branch_reused else
                "other_case_synthetic_dataset_mode" if branch_toy else None
            ),
            "source_candidate_available": source_medication is not None,
            "source_candidate_reference": source_medication[0] if source_medication is not None else None,
            "source_medication_request_sha256": source_request_sha256,
            "toy_analogue": deepcopy(analogue) if branch_toy else None,
        }
        derivatives.append({
            "schema": "onkorag.therapy-proposal-derivative/v1",
            "branch": branch,
            "modalities": list(modalities),
            "discussion_branch": True,
            "clinical_order": False,
            "careplan": plan,
            "mii_envelope": envelope,
            "eligibility": _eligibility(branch, documented_eligibility),
            "medication_reuse": medication_reuse,
            "provenance": {
                "synthetic": True,
                "model_derived": True,
                "observed": False,
                "clinical_recommendation": False,
                "clinical_review_required": True,
                "toy_analogue": branch_toy,
                "source_careplan_sha256": source_careplan_sha256,
            },
            "general_modality_context": deepcopy(context),
            "mii_scope": {
                "profile": PROFILE_URL,
                "claim": "field_report_envelope_and_minimum_profile_element_audit_only",
                "therapy_slice_claimed": False,
                "combination_profile_claimed": False,
                "contract_validation": contract_validation,
                "limitations": [
                    "The contract is not a full FHIR/MII schema, invariant, terminology, or clinical validator.",
                    "OP/ST ServiceRequests and general or mixed RequestGroups are not asserted as MII therapy-recommendation slices.",
                    "MII MTB 2026.0.1 combination actions permit MedicationRequest resources and forbid nested actions; these general groups do not declare that profile.",
                    "A model-derived draft is not evidence of an MTB decision, clinician review, consent, administration, or outcome.",
                ] + ([
                    "Toy analogue values are cross-case synthetic dataset modes, not patient-specific evidence or clinical dosing."
                ] if branch_toy else []),
            },
            "base_fhir_scope": {
                "version": "R4",
                "claim": "proposal_only_structural_discussion_graph",
                "structural_validation": base_validation,
                "request_group_semantics": (
                    "single alternative; exactly-one grouping"
                    if len(modalities) == 1 else
                    "structural all-component grouping; no sequence, schedule, administration, or eligibility claim"
                ),
                "limitations": [
                    "Only local reference integrity, action resource/action XOR, selection codes, and proposal flags are checked.",
                    "No official FHIR validator, terminology binding, profile slice, or clinical semantics validation is performed.",
                    "ServiceRequest and source-preserved or toy-analogue MedicationRequest placeholders use base-R4 doNotPerform; no MII request profile is declared.",
                ],
            },
        })
    return derivatives


__all__ = ["NCI_GENERAL_CONTEXT_URL", "THERAPY_BRANCHES", "generate_therapy_proposals"]
