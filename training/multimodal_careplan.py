"""Deterministic proposal-only multimodal CarePlans for synthetic workflow tests.

OP follows repository terminology for operation/surgery. ST follows the same
repository terminology for Strahlentherapie/radiotherapy, not systemic therapy.
CH is used as the generic systemic-therapy discussion track. Nothing emitted by
this module is clinical advice, an administered treatment, or guideline-valid.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import hashlib
import json
import uuid

from onkorag.research.therapy_combination_catalog import enumerate_therapy_careplans


VERSION = "multimodal-careplan-toy/v2-all-ordered-therapy-combinations"
RECORDED = "2026-11-07T00:00:00Z"
SYSTEM = "urn:onkorag:toy-multimodal-modality"
PROVENANCE = "urn:onkorag:provenance"
MODALITIES = {
    "OP": {"display": "Operation / surgery assessment", "kind": "surgery"},
    "ST": {"display": "Strahlentherapie / radiotherapy assessment", "kind": "radiation"},
    "CH": {"display": "Systemic therapy assessment", "kind": "systemic_therapy"},
    "SUP": {"display": "Supportive care assessment", "kind": "supportive_care"},
}
_PATHWAY_IDS = {
    "OP": "op_only",
    "ST": "st_only",
    "CH": "systemic_only",
    "OP_then_ST": "op_then_st",
    "ST_then_OP": "st_then_op",
    "OP_then_ST_then_CH": "op_st_systemic",
    "CH_then_OP_then_ST": "systemic_op_st",
    "OP_then_CH": "op_then_systemic",
    "ST+CH": "combined_st_systemic",
}
_PATHWAY_ORDER = (
    "OP",
    "ST",
    "OP_then_ST",
    "ST_then_OP",
    "OP_then_ST_then_CH",
    "CH_then_OP_then_ST",
    "OP_then_CH",
    "ST+CH",
)
PATHWAYS = tuple(
    {
        "id": _PATHWAY_IDS.get(row["id"], row["id"].lower()),
        "steps": tuple(tuple(group) for group in row["phases"]),
        "justification": "Toy ordered therapy combination; eligibility, timing and concurrency require review.",
    }
    for row in sorted(
        enumerate_therapy_careplans(),
        key=lambda row: _PATHWAY_ORDER.index(row["id"]) if row["id"] in _PATHWAY_ORDER else 100,
    )
)
CHECKS = {
    "OP": (
        "localized/resectable disease verified",
        "operative and anaesthetic fitness reviewed",
        "patient preferences documented",
    ),
    "ST": (
        "radiation indication and target reviewed",
        "prior radiation and anatomy reviewed",
        "planning imaging available",
    ),
    "CH": (
        "subtype and stage reviewed",
        "organ function and interactions reviewed",
        "regimen-specific contraindications reviewed",
    ),
    "SUP": ("symptom burden reviewed", "psychosocial and practical needs reviewed"),
}


def _id(case_key, label):
    return label + "-" + hashlib.sha256((VERSION + "|" + case_key + "|" + label).encode()).hexdigest()[:20]


def _full_url(resource_id):
    return "urn:uuid:" + str(uuid.UUID(hashlib.sha256(resource_id.encode()).hexdigest()[:32]))


def _tags(*codes):
    return {"tag": [{"system": PROVENANCE, "code": code} for code in codes]}


def _service_request(case_key, subject, code, phase, order):
    modality = MODALITIES[code]
    resource_id = _id(case_key, f"request-{phase}-{order}-{code.lower()}")
    return {
        "resourceType": "ServiceRequest",
        "id": resource_id,
        "status": "draft",
        "intent": "proposal",
        "subject": {"reference": "Patient/" + subject},
        "code": {
            "coding": [{"system": SYSTEM, "code": code, "display": modality["display"]}],
            "text": modality["display"],
        },
        "category": [{"coding": [{"system": SYSTEM, "code": modality["kind"]}]}],
        "priority": "routine",
        "authoredOn": RECORDED,
        "note": [
            {
                "text": "Synthetic workflow proposal only; requires independent specialist review and is not clinical advice."
            }
        ],
        "extension": [
            {"url": "urn:onkorag:toy-sequence-phase", "valueInteger": phase},
            {"url": "urn:onkorag:eligibility-status", "valueCode": "unknown_requires_review"},
            {"url": "urn:onkorag:contraindication-status", "valueCode": "unknown_requires_review"},
            {"url": "urn:onkorag:clinical-advice", "valueBoolean": False},
        ],
        "meta": _tags("synthetic", "toy", "proposal-only", "not-observed"),
    }


def _medication_request(case_key, subject, phase, order):
    resource_id = _id(case_key, f"medication-{phase}-{order}")
    return {
        "resourceType": "MedicationRequest",
        "id": resource_id,
        "status": "draft",
        "intent": "proposal",
        "subject": {"reference": "Patient/" + subject},
        "authoredOn": RECORDED,
        "medicationCodeableConcept": {
            "coding": [{"system": SYSTEM, "code": "CH", "display": "Systemic therapy class discussion"}]
        },
        "dosageInstruction": [
            {
                "text": "Dose unavailable: no reviewed regimen-specific numeric dose is supplied by this toy pathway."
            }
        ],
        "note": [
            {"text": "No drug, regimen, route, dose, schedule, efficacy, or safety recommendation is made."}
        ],
        "extension": [
            {"url": "urn:onkorag:dose-support-status", "valueCode": "unsupported_numeric_dose_omitted"},
            {"url": "urn:onkorag:clinical-advice", "valueBoolean": False},
            {"url": "urn:onkorag:toy-sequence-phase", "valueInteger": phase},
        ],
        "meta": _tags("synthetic", "toy", "proposal-only", "not-observed", "dose-unavailable"),
    }


def _check_request(case_key, subject, code, phase, index, text):
    resource_id = _id(case_key, f"check-{phase}-{index}-{code.lower()}")
    return {
        "resourceType": "ServiceRequest",
        "id": resource_id,
        "status": "draft",
        "intent": "proposal",
        "subject": {"reference": "Patient/" + subject},
        "code": {
            "coding": [
                {"system": SYSTEM, "code": "CHECK", "display": "Eligibility / contraindication check"}
            ],
            "text": text,
        },
        "reasonCode": [{"text": MODALITIES[code]["display"]}],
        "note": [{"text": "Unknown until reviewed; this check is not evidence that eligibility is met."}],
        "extension": [{"url": "urn:onkorag:check-result", "valueCode": "unknown_not_assessed"}],
        "meta": _tags("synthetic", "toy", "eligibility-unresolved", "not-observed"),
    }


def _follow_up(case_key, subject, sequence_length):
    resource_id = _id(case_key, "follow-up")
    return {
        "resourceType": "ServiceRequest",
        "id": resource_id,
        "status": "draft",
        "intent": "proposal",
        "subject": {"reference": "Patient/" + subject},
        "code": {
            "coding": [
                {"system": SYSTEM, "code": "FOLLOWUP", "display": "Multidisciplinary follow-up review"}
            ]
        },
        "occurrenceTiming": {
            "repeat": {"frequency": 1, "period": 30, "periodUnit": "d", "count": sequence_length + 1}
        },
        "note": [{"text": "Toy follow-up cadence for workflow testing only; not a clinical schedule."}],
        "meta": _tags("synthetic", "toy", "proposal-only", "not-observed"),
    }


def _referral(case_key, subject, specialty, phase):
    resource_id = _id(case_key, f"referral-{phase}-{specialty}")
    return {
        "resourceType": "ServiceRequest",
        "id": resource_id,
        "status": "draft",
        "intent": "proposal",
        "subject": {"reference": "Patient/" + subject},
        "code": {
            "coding": [{"system": SYSTEM, "code": "REFERRAL", "display": "Specialist referral"}],
            "text": specialty,
        },
        "note": [{"text": "Toy referral proposal; does not establish clinical need or acceptance."}],
        "meta": _tags("synthetic", "toy", "proposal-only", "not-observed"),
    }


def build_multimodal_careplan(case_key, pathway_index):
    if (
        not isinstance(case_key, str)
        or not case_key
        or isinstance(pathway_index, bool)
        or not isinstance(pathway_index, int)
    ):
        raise ValueError("case_key and integer pathway_index required")
    pathway = PATHWAYS[pathway_index % len(PATHWAYS)]
    subject = _id(case_key, "subject")
    patient = {
        "resourceType": "Patient",
        "id": subject,
        "meta": _tags("synthetic", "toy", "minimal-placeholder"),
    }
    resources = [patient]
    activities = []
    checks = []
    orders = []
    for phase, group in enumerate(pathway["steps"], 1):
        for order, code in enumerate(group, 1):
            request = _service_request(case_key, subject, code, phase, order)
            resources.append(request)
            orders.append(request["id"])
            activities.append({"reference": {"reference": "ServiceRequest/" + request["id"]}})
            if code == "CH":
                medication = _medication_request(case_key, subject, phase, order)
                resources.append(medication)
                orders.append(medication["id"])
                activities.append({"reference": {"reference": "MedicationRequest/" + medication["id"]}})
            specialty = {
                "OP": "surgical oncology review",
                "ST": "radiation oncology review",
                "CH": "medical oncology review",
            }[code]
            referral = _referral(case_key, subject, specialty, phase)
            resources.append(referral)
            orders.append(referral["id"])
            activities.append({"reference": {"reference": "ServiceRequest/" + referral["id"]}})
            for index, text in enumerate(CHECKS[code]):
                check = _check_request(case_key, subject, code, phase, index, text)
                resources.append(check)
                checks.append(check["id"])
    supportive = _service_request(case_key, subject, "SUP", len(pathway["steps"]) + 1, 1)
    resources.append(supportive)
    orders.append(supportive["id"])
    activities.append({"reference": {"reference": "ServiceRequest/" + supportive["id"]}})
    for index, text in enumerate(CHECKS["SUP"]):
        check = _check_request(case_key, subject, "SUP", len(pathway["steps"]) + 1, index, text)
        resources.append(check)
        checks.append(check["id"])
    followup = _follow_up(case_key, subject, len(pathway["steps"]))
    resources.append(followup)
    orders.append(followup["id"])
    activities.append({"reference": {"reference": "ServiceRequest/" + followup["id"]}})

    alternatives = [candidate["id"] for candidate in PATHWAYS if candidate["id"] != pathway["id"]][:3]
    decision = {
        "resourceType": "RequestGroup",
        "id": _id(case_key, "alternatives"),
        "status": "draft",
        "intent": "proposal",
        "subject": {"reference": "Patient/" + subject},
        "action": [
            {
                "title": candidate,
                "selectionBehavior": "any",
                "description": "Toy alternative; eligibility and sequencing remain unresolved.",
            }
            for candidate in alternatives
        ],
        "note": [
            {"text": "Alternatives are workflow fixtures, not recommendations or guideline statements."}
        ],
        "meta": _tags("synthetic", "toy", "decision-alternatives", "not-observed"),
    }
    resources.append(decision)
    plan = {
        "resourceType": "CarePlan",
        "id": _id(case_key, "careplan"),
        "status": "draft",
        "intent": "proposal",
        "subject": {"reference": "Patient/" + subject},
        "created": RECORDED,
        "title": "Toy multimodal pathway: " + pathway["id"],
        "description": pathway["justification"]
        + " Not clinical advice and not asserted to be guideline-valid.",
        "activity": activities,
        "supportingInfo": [{"reference": "RequestGroup/" + decision["id"]}],
        "note": [
            {"text": "Every eligibility and contraindication result is unknown until reviewed."},
            {
                "text": "Numeric systemic-therapy doses are omitted because no reviewed regimen-specific dose supports this toy track."
            },
        ],
        "extension": [
            {"url": "urn:onkorag:pathway-id", "valueCode": pathway["id"]},
            {"url": "urn:onkorag:clinical-advice", "valueBoolean": False},
            {"url": "urn:onkorag:guideline-validity-claimed", "valueBoolean": False},
            {
                "url": "urn:onkorag:therapy-code-meaning",
                "valueString": "OP=surgery; ST=radiotherapy; CH=systemic therapy discussion",
            },
        ],
        "meta": _tags("synthetic", "toy", "proposal-only", "not-observed", "not-clinical-advice"),
    }
    resources.append(plan)
    provenance = {
        "resourceType": "Provenance",
        "id": _id(case_key, "provenance"),
        "recorded": RECORDED,
        "target": [{"reference": resource["resourceType"] + "/" + resource["id"]} for resource in resources],
        "agent": [{"type": {"text": "synthetic generator"}, "who": {"display": VERSION}}],
        "entity": [
            {
                "role": "source",
                "what": {
                    "identifier": {
                        "system": "urn:onkorag:source",
                        "value": "repository-terminology-and-toy-assumptions",
                    }
                },
            }
        ],
        "reason": [
            {"text": "Deterministic training fixture only; no patient facts, advice, or guideline claim."}
        ],
        "meta": _tags("synthetic", "toy", "not-observed"),
    }
    resources.append(provenance)
    bundle = {
        "resourceType": "Bundle",
        "id": _id(case_key, "bundle"),
        "type": "collection",
        "entry": [{"fullUrl": _full_url(resource["id"]), "resource": resource} for resource in resources],
    }
    result = {
        "schema": VERSION,
        "case_id": case_key,
        "pathway": deepcopy(pathway),
        "bundle": bundle,
        "validation": validate_multimodal_careplan(bundle, pathway["id"]),
    }
    return result


def validate_multimodal_careplan(bundle, expected_pathway=None):
    if (
        not isinstance(bundle, dict)
        or bundle.get("resourceType") != "Bundle"
        or bundle.get("type") != "collection"
    ):
        raise ValueError("FHIR collection Bundle required")
    entries = bundle.get("entry")
    if not isinstance(entries, list) or not entries:
        raise ValueError("Bundle entries required")
    resources = [entry.get("resource") for entry in entries]
    if any(
        not isinstance(resource, dict) or not resource.get("resourceType") or not resource.get("id")
        for resource in resources
    ):
        raise ValueError("resource identity missing")
    identities = {(resource["resourceType"], resource["id"]) for resource in resources}
    if len(identities) != len(resources) or len({entry.get("fullUrl") for entry in entries}) != len(entries):
        raise ValueError("duplicate resource identity")
    patients = [resource for resource in resources if resource["resourceType"] == "Patient"]
    plans = [resource for resource in resources if resource["resourceType"] == "CarePlan"]
    provenance = [resource for resource in resources if resource["resourceType"] == "Provenance"]
    if len(patients) != 1 or len(plans) != 1 or len(provenance) != 1:
        raise ValueError("exactly one Patient, CarePlan and Provenance required")
    plan = plans[0]
    if plan.get("status") != "draft" or plan.get("intent") != "proposal":
        raise ValueError("CarePlan must remain draft proposal")
    pathway = next(
        (
            extension.get("valueCode")
            for extension in plan.get("extension", [])
            if extension.get("url") == "urn:onkorag:pathway-id"
        ),
        None,
    )
    if expected_pathway is not None and pathway != expected_pathway:
        raise ValueError("pathway identity mismatch")
    requests = [
        resource
        for resource in resources
        if resource["resourceType"] in {"ServiceRequest", "MedicationRequest"}
    ]
    if not requests or any(
        resource.get("status") != "draft" or resource.get("intent") != "proposal" for resource in requests
    ):
        raise ValueError("all requests must remain draft proposals")
    if any(resource["resourceType"] == "MedicationAdministration" for resource in resources):
        raise ValueError("MedicationAdministration forbidden")
    for medication in (resource for resource in resources if resource["resourceType"] == "MedicationRequest"):
        for dosage in medication.get("dosageInstruction", []):
            if (
                dosage.get("doseAndRate")
                or dosage.get("maxDosePerPeriod")
                or dosage.get("maxDosePerAdministration")
            ):
                raise ValueError("unsupported numeric dose must be omitted")
        if not any(
            extension.get("url") == "urn:onkorag:dose-support-status"
            and extension.get("valueCode") == "unsupported_numeric_dose_omitted"
            for extension in medication.get("extension", [])
        ):
            raise ValueError("dose support status missing")
    references = []
    for activity in plan.get("activity", []):
        reference = (activity.get("reference") or {}).get("reference")
        if not isinstance(reference, str) or "/" not in reference:
            raise ValueError("CarePlan activity reference invalid")
        references.append(tuple(reference.split("/", 1)))
    if any(reference not in identities for reference in references):
        raise ValueError("CarePlan activity reference unresolved")
    checks = [
        resource
        for resource in resources
        if resource["resourceType"] == "ServiceRequest"
        and any(
            extension.get("url") == "urn:onkorag:check-result" for extension in resource.get("extension", [])
        )
    ]
    if not checks or any(
        not any(
            extension.get("valueCode") == "unknown_not_assessed" for extension in check.get("extension", [])
        )
        for check in checks
    ):
        raise ValueError("eligibility checks must fail closed")
    modality_codes = {
        coding.get("code")
        for resource in requests
        for coding in (resource.get("code") or {}).get("coding", [])
    }
    return {
        "status": "valid",
        "pathway": pathway,
        "resources": len(resources),
        "service_requests": sum(resource["resourceType"] == "ServiceRequest" for resource in resources),
        "medication_requests": sum(resource["resourceType"] == "MedicationRequest" for resource in resources),
        "eligibility_checks": len(checks),
        "modality_codes": sorted(code for code in modality_codes if code in MODALITIES),
        "numeric_doses": 0,
        "medication_administrations": 0,
        "clinical_advice": False,
        "guideline_validity_claimed": False,
    }


def materialize_multimodal_careplans(root: Path, output: Path):
    source = root / "experiments" / "evidence-variants-reviewed"
    manifest_path = source / "input-manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    cases_out = output / "cases"
    cases_out.mkdir(parents=True, exist_ok=True)
    rows = []
    pathway_counts = {pathway["id"]: 0 for pathway in PATHWAYS}
    totals = {
        "patients": 0,
        "resources": 0,
        "service_requests": 0,
        "medication_requests": 0,
        "eligibility_checks": 0,
        "numeric_doses": 0,
        "medication_administrations": 0,
    }
    source_hashes = {}
    for index, item in enumerate(sorted(manifest, key=lambda row: row["case_id"])):
        case_id = item["case_id"]
        source_case = source / "cases" / (case_id + ".json")
        before = hashlib.sha256(source_case.read_bytes()).hexdigest()
        result = build_multimodal_careplan(case_id, index)
        after = hashlib.sha256(source_case.read_bytes()).hexdigest()
        if before != after:
            raise ValueError("source case changed during multimodal materialization")
        source_hashes[case_id] = before
        (cases_out / (case_id + ".json")).write_text(json.dumps(result, indent=2), encoding="utf-8")
        validation = result["validation"]
        rows.append(
            {"case_id": case_id, "pathway": result["pathway"]["id"], "artifact": "cases/" + case_id + ".json"}
        )
        pathway_counts[result["pathway"]["id"]] += 1
        totals["patients"] += 1
        for key in totals:
            if key != "patients":
                totals[key] += validation[key]
    if manifest_bytes != manifest_path.read_bytes():
        raise ValueError("source manifest changed during multimodal materialization")
    if any(count == 0 for count in pathway_counts.values()):
        raise ValueError("all multimodal pathway variants must be represented")
    (output / "input-manifest.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    source_digest = hashlib.sha256(
        json.dumps(sorted(source_hashes.values()), separators=(",", ":")).encode()
    ).hexdigest()
    summary = {
        "status": "valid",
        **totals,
        "pathway_counts": pathway_counts,
        "terminology": {
            "OP": "operation/surgery",
            "ST": "Strahlentherapie/radiotherapy",
            "CH": "systemic therapy discussion",
        },
        "source_cases_modified": False,
        "source_case_digest": source_digest,
        "clinical_advice": False,
        "guideline_validity_claimed": False,
        "unsupported_numeric_doses_omitted": True,
        "external_requests": 0,
        "gpu_jobs": 0,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
