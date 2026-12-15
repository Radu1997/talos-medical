"""Offline validators for separately typed patient molecular evidence bridges."""
from __future__ import annotations

import math

from onkorag.data.spatial_mri.contract import ContractError, sha256_json
from onkorag.data.spatial_mri.patient_evidence import operation_allowed
from onkorag.integrations.spatial_alphagenome import (
    audit_conditioning, normalize_teacher_output, paired_track_delta, validate_offline_record,
)
from onkorag.integrations.spatial_proteome import structure_context_key, structure_features, structure_qc, validate_affinity


def _mapping(value, name):
    if not isinstance(value, dict):
        raise ContractError("invalid_" + name)
    return value


def _digest(value, field):
    if not isinstance(value, str) or len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise ContractError("invalid_" + field)
    return value


def _finite_vector(value, name, *, nonnegative=False):
    if not isinstance(value, list) or not value:
        raise ContractError("invalid_" + name)
    if any(isinstance(item, bool) or not isinstance(item, (int, float)) or not math.isfinite(item) or nonnegative and item < 0
           for item in value):
        raise ContractError("invalid_" + name)
    return [float(item) for item in value]


def _close(left, right, tolerance=1e-6):
    return abs(left - right) <= tolerance


def verify_boltz(manifest, record):
    """Verify exact sequence/context reuse without launching a fold."""
    payload = _mapping(record.get("payload"), "boltz_payload")
    request = _mapping(payload.get("request"), "boltz_request")
    if record["identity"]["scope"] == "matched_case" and payload.get("patient_genotype_verified") is not True:
        raise ContractError("patient_genotype_unverified")
    if request.get("transcript_accession") != payload.get("transcript_accession") or request.get("phasing_status") != "phased" \
            or payload.get("phasing_status") != "phased":
        raise ContractError("boltz_isoform_or_phasing_mismatch")
    sequence = request.get("expected_sequence")
    if payload.get("sequence") != sequence:
        raise ContractError("boltz_sequence_mismatch")
    key = structure_context_key(sequence, payload.get("context"))
    if payload.get("cache_key") != key["cache_key"]:
        raise ContractError("boltz_context_mismatch")
    structure = _mapping(payload.get("structure"), "structure_record")
    qc = structure_qc(structure, expected_sequence=sequence, expected_chains=request.get("chains"))
    if not qc["qc_pass"]:
        raise ContractError("boltz_structure_qc_failed", ",".join(qc["reasons"]))
    if set(request.get("chains") or []) != set(payload["context"]["chains"]):
        raise ContractError("boltz_chain_context_mismatch")
    for field in ("ligands", "cofactors", "ptms"):
        if request.get(field) != payload["context"][field]:
            raise ContractError("boltz_molecular_context_mismatch", field)
    affinity = payload.get("affinity")
    if affinity is not None:
        affinity = validate_affinity(affinity)
    forbidden = {"docking_energy", "delta_g", "tissue_response", "treatment_rank"}
    if forbidden & set(payload):
        raise ContractError("unsupported_boltz_functional_inference")
    features = structure_features(structure)
    return {"status": "available", "origin": "predicted_structure", "cache_key": key["cache_key"],
            "residue_coverage": qc["residue_coverage"], "confidence": features["confidence"], "affinity": affinity,
            "protein_abundance": None, "activity": None, "tissue_response": None,
            "functional_effect_requires_independent_assay": True, "clinical_release": False}


def _track_identity(track, record, sequence_field):
    _mapping(track, "alphagenome_track")
    if track.get("model_version") != record.get("model_version") or track.get("context_sha256") != record.get("input_context_sha256"):
        raise ContractError("teacher_context_mismatch")
    if track.get("sequence_sha256") != record.get(sequence_field):
        raise ContractError("teacher_sequence_mismatch")
    if not isinstance(track.get("genomic_bins"), list) or not track["genomic_bins"]:
        raise ContractError("missing_track_genomic_bins")
    if not isinstance(track.get("gene_ids"), list) or not track["gene_ids"] or len(set(track["gene_ids"])) != len(track["gene_ids"]):
        raise ContractError("invalid_track_gene_axis")
    if len(track["genomic_bins"]) != len(track.get("track", [])) or len(track["gene_ids"]) != len(track["track"]):
        raise ContractError("track_support_length_mismatch")


def verify_alphagenome(manifest, record):
    """Check full REF/ALT support and retain the teacher's effect semantics."""
    payload = _mapping(record.get("payload"), "alphagenome_payload")
    teacher = _mapping(payload.get("record"), "teacher_record")
    if record["identity"]["scope"] == "matched_case" and payload.get("patient_genotype_verified") is not True:
        raise ContractError("patient_genotype_unverified")
    variant = validate_offline_record(teacher, payload.get("variant"), expected_reference=payload.get("expected_reference"))
    reference = payload.get("reference_track")
    alternate = payload.get("alternate_track")
    _track_identity(reference, teacher, "sequence_ref_sha256")
    _track_identity(alternate, teacher, "sequence_alt_sha256")
    if reference["genomic_bins"] != alternate["genomic_bins"] or reference["gene_ids"] != alternate["gene_ids"]:
        raise ContractError("paired_track_support_mismatch")
    delta = paired_track_delta(reference, alternate, scorer=teacher["scorer"])
    output = normalize_teacher_output(payload.get("output"))
    conditioning = audit_conditioning(payload.get("conditioning"), payload.get("held_out_patient_ids", []),
                                      inference_mode=payload.get("inference_mode", "conditional_inference"))
    if not conditioning["passed"]:
        raise ContractError("target_conditioning_leakage", ",".join(conditioning["reasons"]))
    if payload.get("inference_mode") == "mri_genotype_inference" and \
            set(payload.get("conditioning_inputs", [])) & {"target_spatial_assay", "spatial_transcriptomics", "rna_alt_fraction"}:
        raise ContractError("target_conditioning_leakage")
    return {"status": output["status"], "origin": "predicted_regulatory_evidence", "variant_id": variant["variant_id"],
            "effect_type": output.get("effect_type"), "estimate": output.get("signed_log2_effect"),
            "raw_value": output.get("raw_value"), "raw_units": output.get("raw_units"),
            "unsigned_score": output.get("signed_expression_eligible") is False,
            "max_abs_delta": delta["max_abs_delta"], "patient_observed": False,
            "conditioning_passed": True, "clinical_release": False}


def verify_cellgemma(manifest, record):
    """Independently verify a complete receipt and its decoder arithmetic."""
    payload = _mapping(record.get("payload"), "cellgemma_payload")
    expected = _mapping(payload.get("expected"), "cellgemma_expected")
    genes = payload.get("gene_axis")
    if not isinstance(genes, list) or not genes or any(not isinstance(gene, str) or not gene for gene in genes) \
            or genes != [gene.upper() for gene in genes] or len(set(genes)) != len(genes):
        raise ContractError("invalid_cellgemma_gene_axis")
    if sha256_json(genes) != _digest(expected.get("gene_axis_sha256"), "gene_axis_sha256"):
        raise ContractError("cellgemma_gene_axis_mismatch")
    engineering_fixture = payload.get("engineering_fixture") is True
    if not engineering_fixture and len(genes) != 19720:
        raise ContractError("cellgemma_fixed_gene_axis_required")
    if payload.get("normalization") != "tahoe" or expected.get("normalization") != "tahoe" \
            or payload.get("units") != "Tahoe log-expression" or expected.get("units") != payload["units"]:
        raise ContractError("cellgemma_normalization_mismatch")
    if payload.get("missing_genes") or payload.get("zero_padded") is not False or payload.get("spot_to_cell_substitution") is not False:
        raise ContractError("cellgemma_unsupported_gene_or_support_conversion")
    for field in ("model_version", "tokenizer_sha256", "decoder_sha256", "baseline_sha256", "prompt_sha256",
                  "prompt_token_ids_sha256"):
        if payload.get(field) != expected.get(field):
            raise ContractError("cellgemma_receipt_identity_mismatch", field)
        if field.endswith("sha256"):
            _digest(payload[field], field)
    generation = payload.get("generation")
    if generation != expected.get("generation") or not isinstance(generation, dict):
        raise ContractError("cellgemma_generation_mismatch")
    maximum = generation.get("max_new_tokens")
    count = payload.get("generated_token_count")
    if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 1 or isinstance(count, bool) \
            or not isinstance(count, int) or not 0 < count < maximum:
        raise ContractError("incomplete_cellgemma_generation")
    if payload.get("stop_reason") != "eos" or payload.get("token_limit_reached") is not False \
            or payload.get("last_token_id") not in payload.get("stop_token_ids", []):
        raise ContractError("incomplete_cellgemma_generation")
    _digest(payload.get("generated_token_ids_sha256"), "generated_token_ids_sha256")
    control = _finite_vector(payload.get("control"), "cellgemma_control", nonnegative=True)
    baseline = _finite_vector(payload.get("baseline"), "cellgemma_baseline", nonnegative=True)
    residual = _finite_vector(payload.get("residual"), "cellgemma_residual")
    decoded = _finite_vector(payload.get("decoded"), "cellgemma_decoded", nonnegative=True)
    change = _finite_vector(payload.get("log_expression_change"), "cellgemma_change")
    if not all(len(vector) == len(genes) for vector in (control, baseline, residual, decoded, change)):
        raise ContractError("cellgemma_vector_axis_mismatch")
    indices = payload.get("modeled_indices")
    if not isinstance(indices, list) or not indices or len(set(indices)) != len(indices) or indices != sorted(indices) \
            or any(isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(genes) for index in indices):
        raise ContractError("invalid_cellgemma_modeled_indices")
    selected = set(indices)
    for index in range(len(genes)):
        if (index in selected) != (residual[index] != 0) or not _close(decoded[index], baseline[index] + residual[index]) \
                or not _close(change[index], decoded[index] - control[index]):
            raise ContractError("cellgemma_decoder_arithmetic_mismatch")
    if payload.get("recognized_signed_tokens") != len(indices):
        raise ContractError("cellgemma_recognized_token_mismatch")
    perturbation = _mapping(payload.get("perturbation"), "cellgemma_perturbation")
    if perturbation != expected.get("perturbation") or perturbation.get("kind") != "chemical_exposure":
        raise ContractError("cellgemma_perturbation_mismatch")
    for field in ("chemical_id", "smiles", "concentration_unit", "exposure", "cell_context", "control_definition"):
        if not isinstance(perturbation.get(field), str) or not perturbation[field]:
            raise ContractError("incomplete_cellgemma_perturbation")
    concentration = perturbation.get("concentration")
    if isinstance(concentration, bool) or not isinstance(concentration, (int, float)) or not math.isfinite(concentration) \
            or concentration <= 0 or perturbation["concentration_unit"] != "uM":
        raise ContractError("invalid_cellgemma_concentration")
    if record["identity"]["scope"] == "matched_case" and record["endpoint"].get("physical_support") != "single_cell":
        raise ContractError("cellgemma_spot_to_cell_substitution")
    return {"status": "available", "origin": "engineering_fixture" if engineering_fixture else "predicted_perturbation",
            "reference_only": record["identity"]["scope"] == "reference_only", "gene_count": len(genes),
            "recognized_signed_tokens": len(indices), "max_abs_expression_change": max(map(abs, change)),
            "patient_response_observed": False, "decoder_arithmetic_verified": True,
            "clinical_release": False}


def verify_molecular_record(manifest, record):
    kind = record["kind"]
    if not operation_allowed(manifest, record["identity"]["evidence_id"], "processing"):
        raise ContractError("processing_not_permitted", record["identity"]["evidence_id"])
    if kind == "boltz":
        return verify_boltz(manifest, record)
    if kind == "alphagenome":
        return verify_alphagenome(manifest, record)
    if kind == "cellgemma":
        return verify_cellgemma(manifest, record)
    raise ContractError("unsupported_molecular_evidence_kind", kind)
