"""Versioned patient/spatial evidence manifests with fail-closed lineage checks.

This module handles bounded metadata only. It never downloads payloads, invokes a
model, or turns a research record into a measured patient Observation.
"""
from __future__ import annotations

import copy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from .contract import ContractError, canonical_json, sha256_json

SCHEMA_VERSION = "talos.patient-spatial-molecular-evidence.v1"
EVIDENCE_KINDS = {"accession", "spatial", "boltz", "alphagenome", "cellgemma"}
OPERATIONS = {"display", "processing", "comparator", "training"}
PRECISE_TIMES = {"minute", "second", "microsecond"}
SECRET_KEYS = {"api_key", "apikey", "token", "secret", "authorization", "password", "credential"}
INSTRUCTION_KEYS = {"instruction", "instructions", "system_prompt", "user_prompt", "prompt_text",
                    "messages", "command", "commands"}
INSTRUCTION_TEXT = re.compile(r"ignore\s+(?:all|previous|prior)|system\s+message|you\s+are\s+chatgpt", re.I)
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")


def _mapping(value, name):
    if not isinstance(value, dict):
        raise ContractError("invalid_" + name)
    return value


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ContractError("missing_" + field)
    return value.strip()


def _digest(value, field="sha256"):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ContractError("invalid_" + field)
    return value


def _identifier(value, field):
    value = _text(value, field)
    if not IDENTIFIER.fullmatch(value):
        raise ContractError("invalid_" + field)
    return value


def _without(value, field):
    return {key: item for key, item in value.items() if key != field}


def seal_manifest(manifest):
    """Seal a constructed manifest; callers must anchor this hash externally."""
    result = copy.deepcopy(_mapping(manifest, "manifest"))
    result.pop("manifest_sha256", None)
    result["manifest_sha256"] = sha256_json(result)
    return result


def reject_untrusted_content(value):
    """Reject secrets and instruction channels before any report composition."""
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = str(key).lower()
            if normalized in SECRET_KEYS or any(normalized.endswith("_" + word)
                    for word in SECRET_KEYS - {"credential", "authorization"}):
                raise ContractError("secret_in_receipt")
            if normalized in INSTRUCTION_KEYS:
                raise ContractError("instruction_channel_in_receipt")
            reject_untrusted_content(item)
    elif isinstance(value, list):
        for item in value:
            reject_untrusted_content(item)
    elif isinstance(value, str) and INSTRUCTION_TEXT.search(value):
        raise ContractError("instruction_text_in_receipt")


def resolve_receipt_path(root, relative_path, expected_sha256):
    """Read one declared file below an explicit root without following escapes."""
    root = Path(root).resolve()
    candidate = Path(relative_path)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ContractError("unsafe_receipt_path")
    path = root.joinpath(candidate)
    if path.is_symlink() or root != path.parent.resolve() and root not in path.parent.resolve().parents:
        raise ContractError("receipt_path_escape")
    resolved = path.resolve()
    if resolved.is_symlink() or root != resolved.parent and root not in resolved.parents:
        raise ContractError("receipt_path_escape")
    try:
        raw = resolved.read_bytes()
    except OSError as error:
        raise ContractError("receipt_unavailable") from error
    if hashlib.sha256(raw).hexdigest() != _digest(expected_sha256, "expected_sha256"):
        raise ContractError("receipt_hash_mismatch")
    return resolved, raw


def load_json_receipt(root, relative_path, expected_sha256):
    _, raw = resolve_receipt_path(root, relative_path, expected_sha256)
    def unique_object(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = item
        return result
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                           parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        raise ContractError("invalid_receipt_json") from error
    if not isinstance(value, dict):
        raise ContractError("invalid_receipt_document")
    return value


def _check_permissions(record):
    permissions = _mapping(record.get("permissions"), "permissions")
    supplied = {operation: permissions.get(operation) for operation in OPERATIONS}
    if any(type(value) is not bool for value in supplied.values()):
        raise ContractError("invalid_operation_permissions")
    receipt = _mapping(permissions.get("receipt"), "permission_receipt")
    for field in ("receipt_sha256", "source_sha256"):
        _digest(receipt.get(field), field)
    _text(receipt.get("issuer"), "permission_issuer")
    allowed = receipt.get("allowed_operations")
    if not isinstance(allowed, list) or set(allowed) - OPERATIONS or len(set(allowed)) != len(allowed):
        raise ContractError("invalid_permission_receipt")
    for operation, enabled in supplied.items():
        if enabled and operation not in allowed:
            raise ContractError("permission_receipt_mismatch", operation)
    if permissions.get("clinical_release") is not False:
        raise ContractError("clinical_release_forbidden")
    return supplied


def _check_identity(identity):
    identity = _mapping(identity, "identity")
    for field in ("evidence_id", "source_release", "study_id"):
        _identifier(identity.get(field), field)
    for field in ("specimen_id", "section_id", "region_id", "geometry_support_sha256"):
        if identity.get(field) is not None and field.endswith("sha256"):
            _digest(identity[field], field)
        elif identity.get(field) is not None:
            _identifier(identity[field], field)
    scope = identity.get("scope")
    if scope not in {"reference_only", "matched_case"}:
        raise ContractError("invalid_case_scope")
    if scope == "matched_case":
        join = _mapping(identity.get("case_join"), "case_join")
        for field in ("study_id", "patient_id", "specimen_id", "linkage_evidence_ref"):
            _identifier(join.get(field), field)
        if join["study_id"] != identity["study_id"] or join["specimen_id"] != identity.get("specimen_id"):
            raise ContractError("case_join_identity_mismatch")
    elif identity.get("case_join") is not None:
        raise ContractError("reference_case_join_forbidden")


def _check_time(time, scope):
    time = _mapping(time, "time")
    if scope == "reference_only" and not time:
        return
    for field in ("collection_time", "result_available_time", "decision_cutoff"):
        value = _text(time.get(field), field)
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ContractError("invalid_time", field) from error
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ContractError("timezone_required", field)
    if time.get("precision") not in PRECISE_TIMES:
        raise ContractError("insufficient_time_precision")
    collection = datetime.fromisoformat(time["collection_time"].replace("Z", "+00:00"))
    available = datetime.fromisoformat(time["result_available_time"].replace("Z", "+00:00"))
    cutoff = datetime.fromisoformat(time["decision_cutoff"].replace("Z", "+00:00"))
    if collection > cutoff or available > cutoff or available < collection:
        raise ContractError("decision_time_use_blocked")


def _check_endpoint(endpoint):
    endpoint = _mapping(endpoint, "endpoint")
    for field in ("name", "units", "provenance", "scope", "physical_support"):
        _text(endpoint.get(field), field)
    resolution = endpoint.get("effective_resolution")
    if resolution is not None and (isinstance(resolution, bool) or not isinstance(resolution, (int, float)) or resolution <= 0):
        raise ContractError("invalid_effective_resolution")
    if "estimate" not in endpoint or "reason" not in endpoint:
        raise ContractError("incomplete_endpoint")
    if endpoint["estimate"] is None and not endpoint["reason"]:
        raise ContractError("unavailable_reason_required")
    uncertainty = endpoint.get("uncertainty")
    if endpoint["estimate"] is not None:
        uncertainty = _mapping(uncertainty, "uncertainty")
        for field in ("target", "kind", "calibration_domain"):
            _text(uncertainty.get(field), field)
        level = uncertainty.get("level")
        if isinstance(level, bool) or not isinstance(level, (int, float)) or not 0 < level < 1:
            raise ContractError("invalid_uncertainty_level")
        count = uncertainty.get("biological_sample_count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ContractError("invalid_biological_sample_count")


def _check_lineage(record, records):
    lineage = _mapping(record.get("lineage"), "lineage")
    for field in ("source_sha256", "configuration_sha256", "code_sha256"):
        _digest(lineage.get(field), field)
    parents = lineage.get("parents")
    if not isinstance(parents, list) or len(set(parents)) != len(parents):
        raise ContractError("invalid_evidence_parents")
    for parent in parents:
        if parent not in records:
            raise ContractError("missing_evidence_parent")
    _text(lineage.get("access_class"), "access_class")
    _text(lineage.get("privacy_scope"), "privacy_scope")


def _check_cycle(evidence_id, records, visiting, visited):
    if evidence_id in visiting:
        raise ContractError("cyclic_evidence_lineage")
    if evidence_id in visited:
        return
    visiting.add(evidence_id)
    for parent in records[evidence_id]["lineage"]["parents"]:
        _check_cycle(parent, records, visiting, visited)
    visiting.remove(evidence_id)
    visited.add(evidence_id)


def validate_manifest(manifest, *, expected_manifest_sha256):
    """Verify the external root anchor, all records, lineage and scoped rights."""
    manifest = _mapping(manifest, "manifest")
    reject_untrusted_content(manifest)
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise ContractError("unsupported_evidence_schema")
    if manifest.get("manifest_sha256") != _digest(expected_manifest_sha256, "expected_manifest_sha256"):
        raise ContractError("manifest_root_mismatch")
    if manifest.get("manifest_sha256") != sha256_json(_without(manifest, "manifest_sha256")):
        raise ContractError("manifest_hash_mismatch")
    if manifest.get("mode") != "shadow" or manifest.get("clinical_release") is not False:
        raise ContractError("shadow_mode_required")
    records = manifest.get("evidence")
    if not isinstance(records, list):
        raise ContractError("invalid_evidence_inventory")
    by_id = {}
    for record in records:
        _mapping(record, "evidence_record")
        identity = record.get("identity")
        _check_identity(identity)
        evidence_id = identity["evidence_id"]
        if evidence_id in by_id:
            raise ContractError("duplicate_evidence_id")
        kind = record.get("kind")
        if kind not in EVIDENCE_KINDS:
            raise ContractError("unsupported_evidence_kind")
        _check_time(record.get("time"), identity["scope"])
        _check_endpoint(record.get("endpoint"))
        _check_permissions(record)
        state = _mapping(record.get("state"), "evidence_state")
        for field in ("verification_status", "scientific_claim_status", "case_linkage_status", "display_scope"):
            _text(state.get(field), field)
        if state.get("clinical_release") is not False:
            raise ContractError("clinical_release_forbidden")
        by_id[evidence_id] = record
    for record in records:
        _check_lineage(record, by_id)
    visited = set()
    for evidence_id in by_id:
        _check_cycle(evidence_id, by_id, set(), visited)
    requests = manifest.get("requests", [])
    if not isinstance(requests, list) or len(set(requests)) != len(requests) or set(requests) - EVIDENCE_KINDS:
        raise ContractError("invalid_evidence_requests")
    return copy.deepcopy(manifest)


def operation_allowed(manifest, evidence_id, operation):
    """Permissions inherit transitively; renaming a derivative changes nothing."""
    if operation not in OPERATIONS:
        raise ContractError("unsupported_evidence_operation")
    records = {record["identity"]["evidence_id"]: record for record in manifest.get("evidence", [])}
    if evidence_id not in records:
        return False
    visiting = set()

    def allowed(record_id):
        if record_id in visiting:
            raise ContractError("cyclic_evidence_lineage")
        visiting.add(record_id)
        record = records[record_id]
        result = record["permissions"].get(operation) is True
        for parent in record["lineage"]["parents"]:
            result = result and allowed(parent)
        visiting.remove(record_id)
        return result

    return allowed(evidence_id)


def validate_case_linkage(manifest, case):
    """Resolve explicit study/patient/specimen joins; source labels are not joins."""
    case = _mapping(case, "case")
    for field in ("study_id", "patient_id", "specimen_id"):
        _identifier(case.get(field), field)
    _text(case.get("decision_cutoff"), "decision_cutoff")
    resolved = {}
    for record in manifest["evidence"]:
        identity = record["identity"]
        evidence_id = identity["evidence_id"]
        if identity["scope"] == "reference_only":
            resolved[evidence_id] = "reference_only"
            continue
        join = identity["case_join"]
        if (join["study_id"], join["patient_id"], join["specimen_id"]) != tuple(case[field] for field in
                ("study_id", "patient_id", "specimen_id")):
            raise ContractError("patient_or_specimen_linkage_mismatch", evidence_id)
        if record["time"]["decision_cutoff"] != case["decision_cutoff"]:
            raise ContractError("decision_cutoff_mismatch", evidence_id)
        if record["state"]["case_linkage_status"] != "verified":
            raise ContractError("case_linkage_not_verified", evidence_id)
        resolved[evidence_id] = "verified_matched_case"
    return resolved


def spa119_reference_manifest(ledger, *, expected_ledger_sha256):
    """Project verified SPA119 receipts into reference-only evidence, never a case join."""
    if isinstance(ledger, (str, Path)):
        raw = Path(ledger).read_bytes()
        if hashlib.sha256(raw).hexdigest() != _digest(expected_ledger_sha256, "expected_ledger_sha256"):
            raise ContractError("ledger_hash_mismatch")
        try:
            ledger = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ContractError("invalid_ledger_json") from error
    elif hashlib.sha256(canonical_json(ledger).encode("utf-8")).hexdigest() != expected_ledger_sha256:
        # In-memory callers must provide the hash of canonical content explicitly.
        raise ContractError("ledger_hash_mismatch")
    reject_untrusted_content(ledger)
    identity = _mapping(ledger.get("hest_identity"), "hest_identity")
    sample = _mapping(identity.get("sample_metadata_from_v1_3_0"), "spa119_metadata")
    if (ledger.get("schema_version") != "spatial-component-accession/v1"
            or ledger.get("status") != "candidate_component_only"
            or sample.get("id") != "SPA119" or identity.get("dataset_revision") != "7e8d5a0b0aace41d8c8ec0f6ecea80e4ad2a61ec"
            or ledger.get("eligible_for_training") is not False or ledger.get("clinical_release") is not False
            or ledger.get("scientific_promotion") is not False):
        raise ContractError("spa119_component_boundary_violation")
    if identity.get("payloads_retained_locally") is not False or identity.get("payloads_retained_remotely") is not False:
        raise ContractError("unexpected_spa119_payload_retention")
    claims = _mapping(ledger.get("scientific_claim_boundaries"), "scientific_claim_boundaries")
    if len([key for key, value in claims.items() if key.startswith(("q2_", "q3_", "spatial_", "conditional_", "mri_", "teacher_"))]) != 9:
        raise ContractError("spa119_claim_inventory_mismatch")
    if any(not str(value).startswith("blocked") for key, value in claims.items() if key not in
           {"previous_preparation_registry_id", "new_registry_assessment_performed"}):
        raise ContractError("spa119_scientific_promotion_forbidden")
    evidence_id = "hest-spa119-reference"
    record = {
        "kind": "accession",
        "identity": {"evidence_id": evidence_id, "source_release": "hest-v1.3.0", "study_id": "HEST-SPA119",
                     "specimen_id": "SPA119", "section_id": "H3", "region_id": None,
                     "geometry_support_sha256": ledger["verification_run"]["alignment_qc"]["sha256"],
                     "scope": "reference_only", "source_sample_label": sample["patient"]},
        "time": {}, "endpoint": {"name": "accession_schema_and_geometry", "units": "bounded_receipt_fields",
            "provenance": "verified_public_component_receipts", "scope": "component_reference_only",
            "physical_support": "deleted_source_payloads_represented_by_sanitized_receipts", "effective_resolution": None,
            "estimate": {"sample_id": "SPA119", "section_id": "H3", "matrix_shape": [510, 14873],
                         "payloads_available": False, "units_and_normalization": "unresolved",
                         "independent_registration_verified": False, "matched_mri": False},
            "reason": None, "uncertainty": {"target": "receipt_integrity", "kind": "not_biological_uncertainty",
                "level": 0.95, "calibration_domain": "not_applicable_receipt_check", "biological_sample_count": 1}},
        "lineage": {"source_sha256": expected_ledger_sha256, "configuration_sha256": ledger["verification_run"]["payload_sha256"]["st/SPA119.h5ad"],
                    "code_sha256": ledger["verification_run"]["verification_report"]["sha256"],
                    "parents": [], "access_class": "public_component_receipt", "privacy_scope": "sanitized_reference_only"},
        "permissions": {"display": True, "processing": False, "comparator": False, "training": False,
            "clinical_release": False, "receipt": {"receipt_sha256": ledger["verification_run"]["verification_report"]["sha256"],
                "source_sha256": expected_ledger_sha256, "issuer": "verified_spa119_component_receipt_boundary",
                "allowed_operations": ["display"]}},
        "state": {"verification_status": "verified_component_receipts", "scientific_claim_status": "all_nine_blocked",
            "case_linkage_status": "not_applicable_reference", "display_scope": "reference_only", "clinical_release": False},
        "payload": {"scientific_claims": copy.deepcopy(claims), "required_next_gates": copy.deepcopy(ledger["required_next_gates"]),
                    "new_registry_assessment_performed": False, "reanalysis_performed": False},
    }
    return seal_manifest({"schema_version": SCHEMA_VERSION, "mode": "shadow", "clinical_release": False,
                          "requests": ["accession"], "evidence": [record]})
