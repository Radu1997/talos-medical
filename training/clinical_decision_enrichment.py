"""Deterministic synthetic oncology workflow records for UI and study-method tests.

These resources emulate documentation shape, not clinical truth. They are added to a
copied bundle and are always tagged synthetic/not-observed.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib


PROVENANCE = "urn:onkorag:provenance"
TIMEPOINT = "urn:onkorag:StructureDefinition/synthetic-timepoint-index"
LOCAL = "urn:onkorag:toy-oncology"
VERSION = "synthetic-clinical-decision-layer/v1"


def _tags():
    return {
        "tag": [
            {"system": PROVENANCE, "code": "synthetic-longitudinal"},
            {"system": PROVENANCE, "code": "not-observed"},
            {"system": PROVENANCE, "code": "clinical-workflow-emulation-only"},
        ]
    }


def _extensions(index):
    return [
        {"url": TIMEPOINT, "valueInteger": index},
        {"url": "urn:onkorag:synthetic-rule-id", "valueString": VERSION},
        {"url": "urn:onkorag:observed", "valueBoolean": False},
    ]


def _code(code, display):
    return {"coding": [{"system": LOCAL, "code": code, "display": display}], "text": display}


def _add(bundle, resource, ids):
    rid = resource.get("id")
    if not isinstance(rid, str) or not rid or rid in ids:
        raise ValueError("clinical decision resource id conflict")
    resource["meta"] = _tags()
    bundle.setdefault("entry", []).append({"resource": resource})
    ids.add(rid)
    return rid


def _ecog(state):
    raw = str((state.get("confounding") or {}).get("performance_status", ""))
    try:
        return int(raw.rsplit("_", 1)[-1])
    except (TypeError, ValueError):
        return None


def _active_components(state):
    exposure = state.get("exposure") or {}
    return deepcopy(exposure.get("components") or []) if exposure.get("exposed") else []


def enrich_clinical_decision_layer(timeline, bundle, patient_key, policy):
    if (
        not isinstance(policy, dict)
        or policy.get("reviewed") is not True
        or policy.get("synthetic_only") is not True
    ):
        raise ValueError("reviewed synthetic clinical-decision policy required")
    patient_ids = [
        entry.get("resource", {}).get("id")
        for entry in bundle.get("entry", [])
        if entry.get("resource", {}).get("resourceType") == "Patient"
    ]
    if len(patient_ids) != 1:
        raise ValueError("one Patient required")
    patient_ref = "Patient/" + patient_ids[0]
    ids = {entry.get("resource", {}).get("id") for entry in bundle.get("entry", [])}
    seed = int(hashlib.sha256((VERSION + "|" + patient_key).encode()).hexdigest()[:16], 16)
    stage = ["II", "III", "IV"][seed % 3]
    grade = 1 + (seed // 3) % 3
    histology = ["invasive ductal carcinoma", "invasive lobular carcinoma", "mixed invasive carcinoma"][
        (seed // 11) % 3
    ]
    diagnosis_id = _add(
        bundle,
        {
            "resourceType": "Condition",
            "id": "synthetic-oncology-diagnosis",
            "clinicalStatus": {
                "coding": [
                    {"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}
                ]
            },
            "verificationStatus": {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                        "code": "provisional",
                    }
                ]
            },
            "code": _code("breast-cancer", "Synthetic breast malignancy"),
            "subject": {"reference": patient_ref},
            "recordedDate": timeline[0]["timestamp"],
            "stage": [
                {
                    "summary": {"text": "Synthetic AJCC stage " + stage},
                    "type": {"text": "AJCC stage group (toy assumption)"},
                }
            ],
            "note": [
                {"text": f"Workflow-emulation diagnosis: {histology}, grade {grade}. Not a pathology result."}
            ],
            "extension": _extensions(0),
        },
        ids,
    )
    pathology_id = _add(
        bundle,
        {
            "resourceType": "DiagnosticReport",
            "id": "synthetic-pathology-report",
            "status": "final",
            "category": [{"text": "Pathology"}],
            "code": _code("pathology-summary", "Synthetic pathology summary"),
            "subject": {"reference": patient_ref},
            "effectiveDateTime": timeline[0]["timestamp"],
            "conclusion": f"Toy workflow assumption: {histology}; Nottingham-like grade {grade}; stage group {stage}.",
            "extension": _extensions(0),
        },
        ids,
    )

    previous_regimen = ()
    for point in timeline:
        index, when = point["index"], point["timestamp"]
        state = point.get("synthetic_study_state") or {}
        disease, exposure = state.get("disease") or {}, state.get("exposure") or {}
        lesions = disease.get("lesions") or []
        resource_ids = []
        lesion_ids = []
        for offset, lesion in enumerate(lesions):
            lesion_id = _add(
                bundle,
                {
                    "resourceType": "Observation",
                    "id": f"synthetic-lesion-{offset + 1}-t{index}",
                    "status": "final",
                    "category": [{"text": "imaging"}],
                    "code": _code("target-lesion-diameter", "Target lesion longest diameter"),
                    "subject": {"reference": patient_ref},
                    "effectiveDateTime": when,
                    "bodySite": {"text": lesion.get("site", "site unavailable")},
                    "valueQuantity": {
                        "value": lesion.get("longest_diameter_mm"),
                        "unit": "mm",
                        "system": "http://unitsofmeasure.org",
                        "code": "mm",
                    },
                    "interpretation": [{"text": disease.get("trajectory_direction", "unavailable")}],
                    "extension": _extensions(index),
                },
                ids,
            )
            lesion_ids.append(lesion_id)
            resource_ids.append(lesion_id)
            point["observation_ids"].append(lesion_id)
        imaging_id = _add(
            bundle,
            {
                "resourceType": "ImagingStudy",
                "id": f"synthetic-imaging-t{index}",
                "status": "available",
                "subject": {"reference": patient_ref},
                "started": when,
                "description": "Synthetic serial CT-like tumor assessment; no source images exist.",
                "extension": _extensions(index),
            },
            ids,
        )
        report_id = _add(
            bundle,
            {
                "resourceType": "DiagnosticReport",
                "id": f"synthetic-response-report-t{index}",
                "status": "final",
                "category": [{"text": "Radiology"}],
                "code": _code("recist-assessment", "Synthetic RECIST-like assessment"),
                "subject": {"reference": patient_ref},
                "effectiveDateTime": when,
                "imagingStudy": [{"reference": "ImagingStudy/" + imaging_id}],
                "result": [{"reference": "Observation/" + rid} for rid in lesion_ids],
                "conclusion": f"Toy RECIST-like category {disease.get('recist_category', 'unavailable')}; {disease.get('trajectory_direction', 'unknown')}.",
                "extension": _extensions(index),
            },
            ids,
        )
        resource_ids.extend([imaging_id, report_id])

        ecog = _ecog(state)
        symptom = min(10, max(0, 2 + index // 3 + len(state.get("adverse_events") or [])))
        physical = max(0, 100 - 8 * (ecog or 0) - 3 * symptom)
        qol = max(0, min(100, physical - 2 * symptom + ((seed + index) % 7)))
        pro_id = _add(
            bundle,
            {
                "resourceType": "Observation",
                "id": f"synthetic-pro-t{index}",
                "status": "final",
                "category": [{"text": "survey"}],
                "code": _code("core-oncology-pro", "Synthetic core oncology patient-reported outcomes"),
                "subject": {"reference": patient_ref},
                "effectiveDateTime": when,
                "component": [
                    {
                        "code": _code("symptom-burden", "Symptom burden"),
                        "valueQuantity": {"value": symptom, "unit": "score (0-10)"},
                    },
                    {
                        "code": _code("physical-function", "Physical function"),
                        "valueQuantity": {"value": physical, "unit": "score (0-100)"},
                    },
                    {
                        "code": _code("quality-of-life", "Global quality of life"),
                        "valueQuantity": {"value": qol, "unit": "score (0-100)"},
                    },
                ],
                "note": [{"text": "Deterministic toy scores; no questionnaire was administered."}],
                "extension": _extensions(index),
            },
            ids,
        )
        resource_ids.append(pro_id)
        point["observation_ids"].append(pro_id)

        proposed = deepcopy(exposure.get("components") or [])
        active = _active_components(state)
        decision_components = proposed if index in {3, 7} else active
        regimen = tuple(row.get("medication") for row in decision_components)
        administrations = []
        for offset, component in enumerate(active):
            dosage = None
            if component.get("dose_value") is not None:
                modifier = (
                    exposure.get("dose_modifier")
                    if isinstance(exposure.get("dose_modifier"), (int, float))
                    else 1.0
                )
                dosage = {
                    "text": "Synthetic protocol-reference exposure",
                    "dose": {
                        "value": round(component["dose_value"] * modifier, 3),
                        "unit": component.get("dose_unit"),
                    },
                    "route": {"text": component.get("route") or "not specified"},
                }
            administration_id = _add(
                bundle,
                {
                    "resourceType": "MedicationAdministration",
                    "id": f"synthetic-medadmin-{offset}-t{index}",
                    "status": "completed",
                    "medicationCodeableConcept": {"text": component.get("medication")},
                    "subject": {"reference": patient_ref},
                    "effectiveDateTime": when,
                    **({"dosage": dosage} if dosage else {}),
                    "note": [
                        {"text": "Synthetic exposure for workflow emulation; not an observed administration."}
                    ],
                    "extension": _extensions(index),
                },
                ids,
            )
            administrations.append(administration_id)
            resource_ids.append(administration_id)

        toxicities = []
        for offset, event in enumerate(state.get("adverse_events") or []):
            toxicity_id = _add(
                bundle,
                {
                    "resourceType": "Observation",
                    "id": f"synthetic-ctcae-{offset}-t{index}",
                    "status": "final",
                    "category": [{"text": "exam"}],
                    "code": _code("ctcae-event", str(event.get("term", "adverse event"))),
                    "subject": {"reference": patient_ref},
                    "effectiveDateTime": when,
                    "valueInteger": event.get("ctcae_grade"),
                    "interpretation": [{"text": "Synthetic CTCAE-like grade"}],
                    "extension": _extensions(index),
                },
                ids,
            )
            toxicities.append(toxicity_id)
            resource_ids.append(toxicity_id)
            point["observation_ids"].append(toxicity_id)

        decision = "continue_observation"
        rationale = "No synthetic exposure assigned in this arm."
        alternatives = ["continued observation", "initiate a ranked regimen after eligibility review"]
        if index in {3, 7}:
            decision = "propose_initial_regimen" if index == 3 else "switch_ranked_regimen"
            rationale = (
                "Baseline burden and toy eligibility review support a protocol proposal."
                if index == 3
                else "Scheduled reassessment selects a distinct ranked regimen for workflow testing."
            )
            alternatives = [
                "continue prior regimen",
                "switch ranked regimen",
                "hold for toxicity",
                "supportive care only",
            ]
        elif active:
            decision = "continue_synthetic_regimen"
            rationale = "Toy response, toxicity, organ-function and preference fields reviewed; no clinical inference."
        contraindications = []
        organ = state.get("organ_function") or {}
        if organ.get("egfr_ml_min_1_73m2", 90) < 60:
            contraindications.append("renal_function_review")
        if organ.get("bilirubin_uln_ratio", 0) > 1.1:
            contraindications.append("hepatic_function_review")
        if organ.get("neutrophils_10e9_l", 9) < 2.2:
            contraindications.append("neutropenia_review")
        preference = ["prioritize disease control", "prioritize lower toxicity", "prioritize oral therapy"][
            (seed + index // 3) % 3
        ]
        changed = bool(index == 7 and regimen and regimen != previous_regimen)
        impression_id = _add(
            bundle,
            {
                "resourceType": "ClinicalImpression",
                "id": f"synthetic-decision-t{index}",
                "status": "completed",
                "subject": {"reference": patient_ref},
                "date": when,
                "problem": [{"reference": "Condition/" + diagnosis_id}],
                "summary": f"{decision}: {rationale}",
                "finding": [
                    {"itemCodeableConcept": _code("decision-alternative", item)} for item in alternatives
                ],
                "note": [
                    {"text": "Patient preference assumption: " + preference},
                    {
                        "text": "Potential constraints: "
                        + (", ".join(contraindications) if contraindications else "none in toy rule")
                    },
                    {"text": "Synthetic multidisciplinary decision record; not medical advice."},
                ],
                "extension": _extensions(index),
            },
            ids,
        )
        resource_ids.append(impression_id)
        procedure_ids = []
        if index in ({1, 6} if seed % 2 else {2, 6}):
            procedure = (
                "image-guided biopsy"
                if index < 3
                else ("radiation planning" if seed % 3 == 0 else "surgical consultation")
            )
            procedure_ids.append(
                _add(
                    bundle,
                    {
                        "resourceType": "Procedure",
                        "id": f"synthetic-procedure-t{index}",
                        "status": "completed",
                        "code": _code("oncology-procedure", procedure),
                        "subject": {"reference": patient_ref},
                        "performedDateTime": when,
                        "reasonReference": [{"reference": "Condition/" + diagnosis_id}],
                        "note": [{"text": "Synthetic workflow event; not an observed procedure."}],
                        "extension": _extensions(index),
                    },
                    ids,
                )
            )
            resource_ids.extend(procedure_ids)
        point["clinical_decision_state"] = {
            "status": "synthetic_workflow_not_observed",
            "rule_id": VERSION,
            "diagnosis": {
                "condition_id": diagnosis_id,
                "pathology_report_id": pathology_id,
                "histology": histology,
                "grade": grade,
                "stage_group": stage,
            },
            "imaging": {
                "study_id": imaging_id,
                "report_id": report_id,
                "lesion_observation_ids": lesion_ids,
                "assessment_schedule": "every synthetic timestamp",
            },
            "decision": {
                "action": decision,
                "rationale": rationale,
                "alternatives": alternatives,
                "regimen": list(regimen),
                "regimen_changed": changed,
                "contraindication_reviews": contraindications,
                "patient_preference": preference,
            },
            "administration_ids": administrations,
            "toxicity_observation_ids": toxicities,
            "procedure_ids": procedure_ids,
            "pro_id": pro_id,
            "pro": {
                "symptom_burden_0_10": symptom,
                "physical_function_0_100": physical,
                "quality_of_life_0_100": qol,
            },
            "resource_ids": resource_ids,
            "provenance": {
                "synthetic": True,
                "observed": False,
                "clinical_ground_truth": False,
                "rule_id": VERSION,
                "patient_facts_modified": False,
            },
        }
        if regimen and (index in {3, 7} or active):
            previous_regimen = regimen
    return timeline


def validate_clinical_decision_layer(timeline, bundle):
    if len(timeline) != 10:
        raise ValueError("ten clinical decision states required")
    resources = {
        entry.get("resource", {}).get("id"): entry.get("resource", {}) for entry in bundle.get("entry", [])
    }
    counts = {
        "states": 0,
        "imaging_reports": 0,
        "patient_reported_outcomes": 0,
        "medication_administrations": 0,
        "procedures": 0,
        "treatment_changes": 0,
        "decision_alternatives": 0,
    }
    for point in timeline:
        state = point.get("clinical_decision_state")
        if not isinstance(state, dict) or state.get("status") != "synthetic_workflow_not_observed":
            raise ValueError("synthetic clinical decision state missing")
        if state.get("provenance", {}).get("observed") is not False:
            raise ValueError("clinical decision state mislabeled as observed")
        counts["states"] += 1
        counts["imaging_reports"] += (
            resources.get(state["imaging"]["report_id"], {}).get("resourceType") == "DiagnosticReport"
        )
        counts["patient_reported_outcomes"] += (
            resources.get(state["pro_id"], {}).get("resourceType") == "Observation"
        )
        counts["medication_administrations"] += len(state.get("administration_ids") or [])
        counts["procedures"] += len(state.get("procedure_ids") or [])
        counts["treatment_changes"] += bool(state.get("decision", {}).get("regimen_changed"))
        counts["decision_alternatives"] += len(state.get("decision", {}).get("alternatives") or [])
        for rid in state.get("resource_ids") or []:
            resource = resources.get(rid)
            tags = {tag.get("code") for tag in (resource or {}).get("meta", {}).get("tag", [])}
            if not resource or "not-observed" not in tags:
                raise ValueError("clinical decision resource lacks synthetic provenance")
    if counts["imaging_reports"] != 10 or counts["patient_reported_outcomes"] != 10:
        raise ValueError("clinical decision coverage incomplete")
    return counts
