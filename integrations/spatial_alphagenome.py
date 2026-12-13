"""Offline AlphaGenome evidence, permissions and conditioning-leakage contracts.

No provider request is made here. Provider fixtures remain predicted evidence
about a sequence, not observations of a patient or permission to train.
"""
from __future__ import annotations

import math

from onkorag.data.spatial_mri.contract import ContractError, sha256_json, validate_variant

SCHEMA_VERSION = "talos.spatial-mri.alphagenome-evidence.v1"
SIGNED_EFFECTS = {"signed_log2_fold_change", "signed_log2_alt_over_ref"}
UNSIGNED_EFFECTS = {"unsigned_mean_absolute_rna_track_difference", "absolute_distance", "quantile", "avi_score"}


def _secret_free(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in {"api_key", "apikey", "token", "secret", "authorization"}:
                raise ContractError("secret_in_receipt")
            _secret_free(item)
    elif isinstance(value, list):
        for item in value:
            _secret_free(item)


def validate_offline_record(record, variant, expected_reference=None):
    normalized = validate_variant(variant, expected_reference=expected_reference)
    if normalized["assembly"] != "GRCh38":
        raise ContractError("wrong_assembly")
    if not isinstance(record, dict):
        raise ContractError("invalid_teacher_record")
    _secret_free(record)
    for field in ("model_version", "scorer", "sequence_ref_sha256", "sequence_alt_sha256", "terms_sha256"):
        if not isinstance(record.get(field), str) or not record[field]:
            raise ContractError("missing_teacher_metadata", field)
    if record.get("provider") != "alphagenome":
        raise ContractError("unsupported_teacher_provider")
    if record.get("coordinate_convention", "1_based") not in {"1_based", "1-based"}:
        raise ContractError("mixed_coordinate_conventions")
    if record.get("transcript_accession") != normalized["transcript_accession"]:
        raise ContractError("transcript_mismatch")
    if (len(normalized["ref"]) > 1 or len(normalized["alt"]) > 1) and record.get("allele_normalization") != "left_aligned_parsimonious":
        raise ContractError("indel_normalization_required")
    if record.get("context") is None or record.get("input_context_sha256") != sha256_json(record["context"]):
        raise ContractError("context_hash_mismatch")
    return normalized


def teacher_cache_key(record):
    """Include model/scorer/sequence/context and permission terms in replay identity."""
    if not isinstance(record, dict):
        raise ContractError("invalid_teacher_record")
    _secret_free(record)
    required = ("model_version", "scorer", "sequence_ref_sha256", "sequence_alt_sha256",
                "input_context_sha256", "terms_sha256")
    if any(not isinstance(record.get(field), str) or not record[field] for field in required):
        raise ContractError("incomplete_teacher_cache_key")
    identity = {field: record[field] for field in required}
    identity["generation_parameters"] = record.get("generation_parameters", {})
    return {"schema_version": SCHEMA_VERSION, "identity": identity, "cache_key": sha256_json(identity)}


def training_permission(artifact, parents=()):
    """Fail closed for unknown rights and every derivative of a restricted artifact."""
    if not isinstance(artifact, dict):
        return {"training_allowed": False, "reason": "rights_not_established"}
    reasons = []
    for field in ("artifact_sha256", "terms_sha256", "model_version"):
        if not isinstance(artifact.get(field), str) or not artifact[field]:
            reasons.append("missing_" + field)
    if artifact.get("terms_verified") is not True or artifact.get("organization_eligible") is not True:
        reasons.append("rights_not_established")
    if artifact.get("training_allowed") is not True or "training" not in artifact.get("permitted_uses", []):
        reasons.append("training_not_explicitly_permitted")
    for parent in parents:
        parent_decision = training_permission(parent)
        if not parent_decision["training_allowed"]:
            reasons.append("restricted_parent_artifact")
    if artifact.get("derivative_of") and not parents:
        reasons.append("parent_permission_required")
    reasons = list(dict.fromkeys(reasons))
    return {
        "training_allowed": not reasons, "reasons": reasons,
        "comparator_allowed": bool(artifact.get("comparator_allowed") is True),
        "parent_permissions_checked": len(parents),
        "renaming_or_embedding_does_not_change_rights": True,
    }


def audit_conditioning(context, held_out_patient_ids, *, inference_mode="conditional_inference"):
    """Reject target-derived or cross-split learned context before fitting/evaluation."""
    if not isinstance(context, dict):
        raise ContractError("invalid_conditioning_context")
    reasons = []
    held_out = set(held_out_patient_ids)
    if held_out & set(context.get("patient_ids", [])):
        reasons.append("held_out_patient_context")
    if context.get("fit_split") != "train" and context.get("learned_context") is True:
        reasons.append("cross_split_learned_context")
    if context.get("contains_target_expression") is True:
        reasons.append("target_conditioning_leakage")
    if inference_mode == "mri_genotype_inference" and context.get("contains_spatial_assay") is True:
        reasons.append("target_conditioning_leakage")
    if context.get("cell_state_supported") is False:
        reasons.append("out_of_domain")
    return {"passed": not reasons, "reasons": reasons, "held_out_patients": len(held_out),
            "context_origin": context.get("origin", "unknown")}


def normalize_teacher_output(output):
    """Preserve unsigned scores and teacher metadata without inventing a sign."""
    if not isinstance(output, dict):
        raise ContractError("invalid_teacher_output")
    status = output.get("status", "available")
    if status != "available":
        reason = output.get("reason") or ("out_of_domain" if status == "out_of_domain" else "model_unavailable")
        return {"status": "unavailable", "reason": reason, "estimate": None,
                "origin": "predicted", "clinical_release": False}
    effect = output.get("effect_type")
    value = output.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ContractError("invalid_teacher_value")
    signed = effect in SIGNED_EFFECTS
    if effect not in SIGNED_EFFECTS | UNSIGNED_EFFECTS:
        raise ContractError("unsupported_teacher_effect")
    return {
        "schema_version": SCHEMA_VERSION, "status": "available", "effect_type": effect,
        "raw_value": float(value), "raw_units": output.get("units"),
        "signed_log2_effect": float(value) if signed else None,
        "signed_expression_eligible": signed,
        "reason": None if signed else "unsigned_teacher_score",
        "origin": "predicted", "patient_measurement_origin": None,
        "teacher_track_label": output.get("teacher_track_label"),
        "teacher_track_is_patient_observation": False,
        "clinical_release": False,
    }


def paired_track_delta(reference, alternate, *, scorer="alt_minus_ref", tolerance=1e-12):
    """Compare matched arrays; identical REF/ALT sequences/context give exactly zero."""
    if not isinstance(reference, dict) or not isinstance(alternate, dict):
        raise ContractError("invalid_paired_tracks")
    for field in ("model_version", "context_sha256"):
        if reference.get(field) != alternate.get(field):
            raise ContractError("teacher_context_mismatch", field)
    left, right = reference.get("track"), alternate.get("track")
    if not isinstance(left, list) or not isinstance(right, list) or len(left) != len(right) or not left:
        raise ContractError("invalid_paired_tracks")
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
           for value in left + right):
        raise ContractError("invalid_teacher_value")
    if scorer == "alt_minus_ref":
        delta = [float(right[index] - left[index]) for index in range(len(left))]
    elif scorer == "log2_alt_over_ref":
        if any(value <= 0 for value in left + right):
            raise ContractError("invalid_log_ratio_input")
        delta = [float(math.log2(right[index] / left[index])) for index in range(len(left))]
    else:
        raise ContractError("unsupported_scorer")
    if reference["sequence_sha256"] == alternate["sequence_sha256"] and left != right:
        raise ContractError("identical_sequence_nonidentical_track")
    return {"scorer": scorer, "delta": delta, "max_abs_delta": max(map(abs, delta)),
            "zero_within_tolerance": max(map(abs, delta)) <= tolerance,
            "origin": "predicted", "patient_observed": False}
