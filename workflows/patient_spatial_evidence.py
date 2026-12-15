"""Deterministic, isolated shadow reports for spatial and molecular evidence."""
from __future__ import annotations

import copy

from onkorag.data.spatial_mri.contract import ContractError
from onkorag.data.spatial_mri.patient_evidence import validate_case_linkage, validate_manifest
from onkorag.integrations.patient_molecular_evidence import verify_molecular_record

REPORT_SCHEMA = "talos.patient-spatial-molecular-shadow-report.v1"
MOLECULAR_KINDS = {"boltz", "alphagenome", "cellgemma"}


def resolve_case(bundle, manifest, decision_date):
    """Resolve a case from FHIR plus the externally anchored case request."""
    patients = [entry["resource"] for entry in bundle.get("entry", [])
                if entry.get("resource", {}).get("resourceType") == "Patient"]
    if len(patients) != 1:
        raise ContractError("invalid_case_patient")
    request = manifest.get("case_request", {})
    if not isinstance(request, dict):
        raise ContractError("invalid_case_request")
    matched = any(record["identity"]["scope"] == "matched_case" for record in manifest["evidence"])
    specimens = [entry["resource"] for entry in bundle.get("entry", [])
                 if entry.get("resource", {}).get("resourceType") == "Specimen"]
    specimen_id = request.get("specimen_id")
    if matched:
        if len(specimens) != 1 or not specimens[0].get("id") or specimen_id != specimens[0]["id"]:
            raise ContractError("case_specimen_resolution_failed")
        if not request.get("study_id") or not request.get("decision_cutoff"):
            raise ContractError("incomplete_case_request")
    return {"patient_id": patients[0]["id"], "study_id": request.get("study_id") or "reference-only",
            "specimen_id": specimen_id or "reference-only",
            "decision_cutoff": request.get("decision_cutoff") or decision_date}


def _without_report(result):
    copied = copy.deepcopy(result)
    copied.get("workflows", {}).pop("spatial_molecular_research", None)
    return copied


def assert_shadow_isolation(before, after):
    """Enforce that only the optional research sidecar changed."""
    if _without_report(before) != _without_report(after):
        raise ContractError("shadow_report_clinical_mutation")


def _unavailable(kind, reason):
    return {"kind": kind, "status": "unavailable", "estimate": None, "reason": reason,
            "uncertainty": None, "patient_observed": False, "clinical_release": False}


def _accession_report(record):
    payload = record["payload"]
    claims = {key: {"status": "blocked", "reason": value} for key, value in payload["scientific_claims"].items()
              if key not in {"previous_preparation_registry_id", "new_registry_assessment_performed"}}
    return {"status": "reference_only", "source": "HEST SPA119 / Patient H / H3",
            "case_linkage": "not_established", "matched_mri": False,
            "observed_receipt_summary": copy.deepcopy(record["endpoint"]["estimate"]),
            "payloads_available": False, "expression_reanalysis_performed": False,
            "scientific_claims": claims, "scientific_claim_count": len(claims),
            "new_registry_assessment_performed": False,
            "limitations": list(payload["required_next_gates"]), "clinical_release": False}


def compose_shadow_report(manifest, case, *, expected_manifest_sha256):
    """Compose bounded research output; failures never fabricate zero measurements."""
    manifest = validate_manifest(manifest, expected_manifest_sha256=expected_manifest_sha256)
    linkage = validate_case_linkage(manifest, case)
    selected = {}
    for record in manifest["evidence"]:
        kind = record["kind"]
        selected.setdefault(kind, []).append(record)
    report = {"schema_version": REPORT_SCHEMA, "mode": "shadow", "status": "research_only",
              "case_linkage": linkage, "accessions": [], "molecular": {}, "clinical_release": False,
              "decision_impact": "none_shadow_sidecar_only", "agent_prompt_modified": False,
              "classifier_input_modified": False, "new_registry_assessment_performed": False}
    for kind in manifest.get("requests", []):
        records = selected.get(kind, [])
        if not records:
            if kind == "accession":
                continue
            report["molecular"][kind] = _unavailable(kind, "evidence_not_supplied")
            continue
        if len(records) != 1:
            report["molecular"][kind] = _unavailable(kind, "ambiguous_evidence_selection")
            continue
        record = records[0]
        if kind == "accession":
            report["accessions"].append(_accession_report(record))
        elif kind == "spatial":
            report["molecular"][kind] = {"status": "available" if record["endpoint"]["estimate"] is not None else "unavailable",
                "estimate": copy.deepcopy(record["endpoint"]["estimate"]), "reason": record["endpoint"]["reason"],
                "uncertainty": copy.deepcopy(record["endpoint"].get("uncertainty")),
                "support": record["endpoint"]["physical_support"], "origin": "measured",
                "case_linkage": linkage[record["identity"]["evidence_id"]], "clinical_release": False}
        elif kind in MOLECULAR_KINDS:
            try:
                result = verify_molecular_record(manifest, record)
                result["uncertainty"] = copy.deepcopy(record["endpoint"].get("uncertainty"))
                result["case_linkage"] = linkage[record["identity"]["evidence_id"]]
                report["molecular"][kind] = result
            except ContractError as error:
                report["molecular"][kind] = _unavailable(kind, error.reason)
    report["status"] = "reference_only" if report["accessions"] and not report["molecular"] else "research_only"
    return report


def attach_shadow_report(result, manifest, case, *, expected_manifest_sha256):
    """Attach after CarePlan finalization and assert every baseline field is invariant."""
    before = copy.deepcopy(result)
    report = compose_shadow_report(manifest, case, expected_manifest_sha256=expected_manifest_sha256)
    result["workflows"]["spatial_molecular_research"] = report
    assert_shadow_isolation(before, result)
    return result


def integration_error_report(error):
    reason = error.reason if isinstance(error, ContractError) else "invalid_optional_evidence_manifest"
    return {"schema_version": REPORT_SCHEMA, "mode": "shadow", "status": "integration_error",
            "reason": reason, "estimate": None, "decision_impact": "none_shadow_sidecar_only",
            "clinical_release": False}
