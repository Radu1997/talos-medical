"""Field-complete audit contract for the MII MTB therapy-plan profile.

FHIR CarePlan remains a normal R4 resource.  Field-by-field availability and
missing-data explanations are returned in a sidecar envelope so the resource
does not acquire non-FHIR properties.
"""

from __future__ import annotations

import re
from typing import Any


PROFILE_URL = (
    "https://www.medizininformatik-initiative.de/fhir/ext/modul-mtb/"
    "StructureDefinition/mii-pr-mtb-therapieplan|2026.0.1"
)
SCHEMA = "onkorag.mtb-careplan-field-report/v1"

# Direct CarePlan elements in the pinned MII MTB 2026.0.1 profile.  The
# activity slices are listed separately because they represent distinct
# recommendation kinds in that profile.
CAREPLAN_FIELDS = (
    "id",
    "meta",
    "implicitRules",
    "language",
    "text",
    "contained",
    "extension",
    "modifierExtension",
    "identifier",
    "instantiatesCanonical",
    "instantiatesUri",
    "basedOn",
    "replaces",
    "partOf",
    "status",
    "intent",
    "category",
    "title",
    "description",
    "subject",
    "encounter",
    "period",
    "created",
    "author",
    "contributor",
    "careTeam",
    "addresses",
    "supportingInfo",
    "goal",
    "activity",
    "note",
)
ACTIVITY_SLICES = (
    "obds",
    "extended",
    "extended/Therapieempfehlung",
    "extended/HumangenetischeBeratung",
    "extended/HistologieEvaluation",
    "extended/Biopsie",
    "extended/Studieneinschlussempfehlung",
)
THERAPY_FIELDS = (
    "therapy.recommendation",
    "therapy.modality",
    "therapy.regimen",
    "therapy.medication",
    "therapy.dose",
    "therapy.schedule",
    "therapy.priority",
    "therapy.evidence",
    "therapy.rationale",
    "therapy.clinical_review",
)
FIELD_PATHS = (
    tuple(f"CarePlan.{name}" for name in CAREPLAN_FIELDS)
    + tuple(f"CarePlan.activity[{name}]" for name in ACTIVITY_SLICES)
    + THERAPY_FIELDS
)
FIELD_KEYS = {}
for _path in FIELD_PATHS:
    if _path.startswith("CarePlan.activity["):
        _slice = _path[len("CarePlan.activity[") : -1].replace("/", ".")
        _key = "activity:" + _slice
    elif _path.startswith("CarePlan."):
        _key = _path.removeprefix("CarePlan.")
    else:
        _key = _path
    FIELD_KEYS[_key] = _path
KEY_FIELDS = {path: key for key, path in FIELD_KEYS.items()}

_CLINICAL_INPUTS = {
    "id": "stable resource ID",
    "meta": "MII MTB profile declaration",
    "implicitRules": "applicable ruleset",
    "language": "declared language",
    "text": "narrative summary",
    "contained": "contained resources",
    "extension": "profile extension data",
    "modifierExtension": "justified modifier extension",
    "identifier": "source plan identifier",
    "instantiatesCanonical": "canonical protocol URL",
    "instantiatesUri": "external protocol URL",
    "basedOn": "prior plan or request reference",
    "replaces": "replaced-plan reference",
    "partOf": "parent-plan reference",
    "status": "documented lifecycle status",
    "intent": "documented plan intent",
    "category": "valid MII planning category",
    "title": "case-specific plan title",
    "description": "evidence-grounded plan description",
    "subject": "patient reference",
    "encounter": "matching encounter reference",
    "period": "documented planning period",
    "created": "source-supported creation date",
    "author": "responsible practitioner or organization",
    "contributor": "contributing practitioner references",
    "careTeam": "care-team references",
    "addresses": "matching condition reference",
    "supportingInfo": "supporting clinical references",
    "goal": "explicit patient-care goal",
    "activity": "structured supported plan activity",
    "note": "cited rationale",
}


def _present(value: Any) -> bool:
    return value is not None and value != "" and value != [] and value != {}


def _resources(bundle: dict | None) -> list[dict]:
    if not isinstance(bundle, dict):
        return []
    return [
        e.get("resource", {})
        for e in bundle.get("entry", [])
        if isinstance(e, dict) and isinstance(e.get("resource"), dict)
    ]


def _activity_slice_present(plan: dict, slice_name: str) -> bool:
    # These are the known element/profile markers in the MII package.  Do not
    # infer a recommendation slice from free text alone.
    markers = {
        "obds": ("oBDS", "obds"),
        "extended": ("mii-pr-mtb-therapieempfehlung", "mii-pr-mtb-therapieempfehlung-kombination"),
        "extended/Therapieempfehlung": ("MedicationRequest", "mii-pr-mtb-therapieempfehlung"),
        "extended/HumangenetischeBeratung": ("humangenetische-beratung",),
        "extended/HistologieEvaluation": ("histologie-evaluation",),
        "extended/Biopsie": ("biopsie",),
        "extended/Studieneinschlussempfehlung": ("studieneinschluss",),
    }[slice_name]
    activities = plan.get("activity", []) if isinstance(plan, dict) else []
    contained = {
        str(r.get("id")): r for r in plan.get("contained", []) if isinstance(r, dict) and r.get("id")
    }
    for activity in activities:
        if not isinstance(activity, dict):
            continue
        if any(marker.lower() in str(activity).lower() for marker in markers):
            return True
        reference = activity.get("reference", {}).get("reference")
        if isinstance(reference, str) and reference.startswith("#"):
            resource = contained.get(reference[1:], {})
            if any(marker.lower() in str(resource).lower() for marker in markers):
                return True
    return False


def _therapy_value(plan: dict, field: str, bundle: dict | None) -> Any:
    activities = plan.get("activity", []) if isinstance(plan, dict) else []
    bundle_resources = _resources(bundle)
    by_ref = {r.get("id"): r for r in bundle_resources if r.get("id")}
    # A CarePlan may legitimately point to contained request resources with
    # local ``#id`` references. Include those resources when auditing therapy
    # fields, while keeping external references unresolved.
    for resource in plan.get("contained", []) if isinstance(plan, dict) else []:
        if isinstance(resource, dict) and resource.get("id"):
            by_ref[resource["id"]] = resource
    references = []
    for activity in activities:
        ref = activity.get("reference", {}).get("reference") if isinstance(activity, dict) else None
        if ref:
            references.append(ref.rsplit("/", 1)[-1].removeprefix("#"))
    linked = [by_ref[r] for r in references if r in by_ref]
    # Resolve RequestGroup action.resource links to contained proposal MedicationRequests.
    # Traverse nested alternatives and referenced groups, resolving each resource once.
    visited = set()
    resolved = []

    def visit_resource(resource):
        key = resource.get('id') or str(id(resource))
        if key in visited:
            return
        visited.add(key)
        resolved.append(resource)
        if resource.get('resourceType') == 'RequestGroup':
            visit_actions(resource.get('action', []))

    def visit_actions(actions):
        for action in actions:
            if not isinstance(action, dict):
                continue
            ref = action.get('resource', {}).get('reference')
            if ref:
                key = ref.rsplit('/', 1)[-1].removeprefix('#')
                if key in by_ref:
                    visit_resource(by_ref[key])
            visit_actions(action.get('action', []))

    for resource in linked:
        visit_resource(resource)
    linked = resolved
    therapy_resources = [
        r for r in linked if r.get("resourceType") in {"MedicationRequest", "RequestGroup", "ServiceRequest"}
    ]
    if field == "therapy.recommendation":
        return therapy_resources
    if field == "therapy.modality":
        modalities = []
        for resource in therapy_resources:
            if resource.get("resourceType") == "MedicationRequest":
                modalities.append("systemic_therapy")
            elif resource.get("resourceType") == "ServiceRequest":
                code = resource.get("code", {})
                text = code.get("text") if isinstance(code, dict) else None
                codings = code.get("coding", []) if isinstance(code, dict) else []
                modalities.extend(
                    c.get("display") or c.get("code") for c in codings if c.get("display") or c.get("code")
                )
                if text:
                    modalities.append(text)
            elif resource.get("resourceType") == "RequestGroup":
                code = resource.get("code", {})
                codings = code.get("coding", []) if isinstance(code, dict) else []
                modalities.extend(
                    c.get("display") or c.get("code") for c in codings if c.get("display") or c.get("code")
                )
                if isinstance(code, dict) and code.get("text"):
                    modalities.append(code["text"])
                for action in resource.get("action", []):
                    code = action.get("code", {}) if isinstance(action, dict) else {}
                    codings = code.get("coding", []) if isinstance(code, dict) else []
                    modalities.extend(
                        c.get("display") or c.get("code")
                        for c in codings
                        if c.get("display") or c.get("code")
                    )
                    if isinstance(code, dict) and code.get("text"):
                        modalities.append(code["text"])
        return modalities
    if field == "therapy.regimen":

        def has_request(actions):
            return any(
                isinstance(a, dict)
                and (bool(a.get('resource', {}).get('reference')) or has_request(a.get('action', [])))
                for a in actions
            )

        return [
            r
            for r in therapy_resources
            if r.get('resourceType') == 'RequestGroup' and has_request(r.get('action', []))
        ]
    if field == "therapy.medication":
        return [
            r.get("medicationCodeableConcept")
            or by_ref.get(
                r.get("medicationReference", {}).get("reference", "").rsplit("/", 1)[-1].removeprefix("#"), {}
            ).get("code")
            or r.get("medicationReference")
            for r in therapy_resources
            if r.get("resourceType") == "MedicationRequest"
        ]
    if field == "therapy.dose":
        return [
            extension
            for r in therapy_resources
            for dose in r.get("dosageInstruction", [])
            for extension in dose.get("extension", [])
            if extension.get("url") in {"urn:onkorag:exact-published-dose-text", "urn:onkorag:target-auc"}
        ] + [
            dose_rate
            for r in therapy_resources
            for dose in r.get("dosageInstruction", [])
            for dose_rate in dose.get("doseAndRate", [])
            if dose_rate.get("doseQuantity") or dose_rate.get("doseRange")
        ]
    if field == "therapy.schedule":
        return [
            dose.get("timing")
            for r in therapy_resources
            for dose in r.get("dosageInstruction", [])
            if dose.get("timing")
        ]
    if field == "therapy.priority":
        return [
            extension
            for r in therapy_resources
            for extension in r.get("extension", [])
            if "empfehlung-prioritaet" in extension.get("url", "")
        ]
    if field == "therapy.evidence":
        return [
            extension
            for r in therapy_resources
            for extension in r.get("extension", [])
            if any(
                marker in extension.get("url", "")
                for marker in ("empfehlung-evidenz", "empfehlung-publikation")
            )
        ]
    if field == "therapy.rationale":
        notes = "\n".join(n.get("text", "") for n in plan.get("note", []) if isinstance(n, dict))
        # A cited observation summary is not a rationale for a treatment.
        # Require an explicit recommendation-rationale marker and a citation.
        explicit = re.search(r"(?:recommendation\s+)?rationale\s*:", notes, re.I)
        return notes if explicit and re.search(r"\[[^\]]+\]", notes) else None
    if field == "therapy.clinical_review":
        # A model output cannot stand in for the documented human review.
        return None
    return None


def field_value(plan: dict, bundle: dict | None, path: str) -> Any:
    if path.startswith("CarePlan.activity["):
        slice_name = path[len("CarePlan.activity[") : -1]
        return plan.get("activity", []) if _activity_slice_present(plan, slice_name) else None
    if path.startswith("therapy."):
        return _therapy_value(plan, path, bundle)
    if path.startswith("CarePlan."):
        return plan.get(path.removeprefix("CarePlan."))
    return None


def _missing_reason(path: str, bundle: dict | None) -> tuple[str, str]:
    if path == "therapy.clinical_review":
        return ("requires_clinician", "No clinician review/sign-off is supplied; AI cannot imply approval.")
    if path.startswith("therapy."):
        required = {
            "therapy.recommendation": "No linked MII therapy-recommendation resource is supplied.",
            "therapy.modality": "No structured recommendation specifies treatment modality.",
            "therapy.regimen": "No linked RequestGroup supplies regimen actions.",
            "therapy.medication": "No linked MedicationRequest supplies a coded drug.",
            "therapy.dose": "No linked MedicationRequest supplies a dose.",
            "therapy.schedule": "No linked MedicationRequest supplies dosage timing.",
            "therapy.priority": "No MII recommendation-priority extension is supplied.",
            "therapy.evidence": "No linked MII evidence grade or publication is supplied.",
            "therapy.rationale": "No cited rationale is present in the CarePlan note.",
        }.get(path, "structured supporting evidence")
        return ("missing_structured_evidence", required)
    element = path.removeprefix("CarePlan.")
    requirement = _CLINICAL_INPUTS.get(element)
    if path.startswith("CarePlan.activity["):
        requirement = "MII activity " + path[len("CarePlan.activity[") : -1]
    return ("missing_source_value", f"Missing from supplied records: {requirement or path}.")


def assess_fields(plan: dict | None, bundle: dict | None) -> dict[str, str | dict[str, str]]:
    """Return exactly one filled/not-assessable decision per contract field."""
    plan = plan if isinstance(plan, dict) else {}
    rows = {}
    for path in FIELD_PATHS:
        value = field_value(plan, bundle, path)
        if _present(value):
            rows[path] = "filled"
        else:
            _, reason = _missing_reason(path, bundle)
            rows[path] = {"not_assessable": reason}
    return rows


def profile_conformance(plan: dict | None) -> dict:
    """Check the profile's minimum required fields without claiming full validation."""
    plan = plan if isinstance(plan, dict) else {}
    required = ("meta", "status", "intent", "category", "description", "subject", "created")
    missing = [name for name in required if not _present(plan.get(name))]
    profile = plan.get("meta", {}).get("profile", []) if isinstance(plan.get("meta"), dict) else []
    if PROFILE_URL not in profile and not any(str(x).startswith(PROFILE_URL.split("|")[0]) for x in profile):
        missing.append("meta.profile:mii-pr-mtb-therapieplan|2026.0.1")
    if plan.get("resourceType") != "CarePlan":
        missing.insert(0, "resourceType:CarePlan")
    return {
        "status": "minimum_fields_present" if not missing else "incomplete",
        "missing": missing,
        "scope": "minimum MII MTB profile elements only; not a full FHIR validator",
    }


def make_envelope(plan: dict | None, bundle: dict | None, *, target: bool = False) -> dict:
    careplan = plan if isinstance(plan, dict) else None
    return {
        "schema": SCHEMA,
        "profile": PROFILE_URL,
        "careplan": careplan,
        "field_report": assess_fields(careplan, bundle),
        "profile_conformance": profile_conformance(careplan),
        "label_provenance": "synthetic_rag_pseudo_label_unverified" if target else "model_output_unverified",
        "clinical_review_required": True,
    }


def compact_envelope(envelope: dict) -> dict:
    """Use short profile-field keys for training; runtime reports stay explicit."""
    result = dict(envelope)
    report = envelope.get("field_report", {})
    result["field_report"] = {KEY_FIELDS[path]: value for path, value in report.items() if path in KEY_FIELDS}
    return result


def expand_field_report(report: Any) -> dict:
    if not isinstance(report, dict):
        return {}
    if set(report).issubset(FIELD_KEYS):
        return {FIELD_KEYS[key]: value for key, value in report.items()}
    return report


def validate_envelope(envelope: Any, bundle: dict | None = None) -> dict:
    if not isinstance(envelope, dict) or envelope.get("schema") != SCHEMA:
        return {"valid": False, "errors": ["missing_contract_schema"], "field_coverage": 0.0}
    rows = envelope.get("field_report")
    errors = []
    if envelope.get("profile") != PROFILE_URL:
        errors.append("unexpected_mtb_profile")
    if envelope.get("clinical_review_required") is not True:
        errors.append("clinical_review_requirement_missing")
    if not isinstance(rows, dict):
        rows = {}
        errors.append("field_report_not_object")
    else:
        original_paths = set(rows)
        rows = expand_field_report(rows)
        if original_paths != set(FIELD_PATHS) and not original_paths.issubset(FIELD_KEYS):
            errors.append("field_report_keys_must_be_profile_paths_or_short_keys")
    plan = envelope.get("careplan")
    plan = plan if isinstance(plan, dict) else {}
    for path in FIELD_PATHS:
        row = rows.get(path)
        if not isinstance(row, (dict, str)):
            errors.append(f"{path}:missing_or_invalid")
            continue
        if isinstance(row, dict) and "not_assessable" in row:
            if not row.get("not_assessable"):
                errors.append(f"{path}:missing_not_assessable_reason")
            if _present(field_value(plan, bundle, path)):
                errors.append(f"{path}:marked_not_assessable_but_value_present")
        elif row != "filled":
            errors.append(f"{path}:invalid_status")
        elif not _present(field_value(plan, bundle, path)):
            errors.append(f"{path}:marked_filled_but_value_missing")
    extra = set(rows) - set(FIELD_PATHS)
    if extra:
        errors.append("unexpected_fields:" + ",".join(sorted(extra)))
    careplan = envelope.get("careplan")
    if careplan is not None and (
        not isinstance(careplan, dict) or careplan.get("resourceType") != "CarePlan"
    ):
        errors.append("careplan_not_fhir_careplan")
    expected_conformance = profile_conformance(careplan)
    reported_conformance = envelope.get("profile_conformance")
    if not isinstance(reported_conformance, dict) or any(
        reported_conformance.get(key) != expected_conformance.get(key) for key in ("status", "missing")
    ):
        errors.append("profile_conformance_report_mismatch")
    return {
        "valid": not errors,
        "errors": errors,
        "field_coverage": len(set(rows) & set(FIELD_PATHS)) / len(FIELD_PATHS),
    }
