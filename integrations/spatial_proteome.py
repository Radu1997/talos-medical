"""Sequence-specific, segment-linked proteome hypotheses and exact-context cache.

This adapter never launches a fold. Predicted coordinates, experimental
structures, confidence, abundance and tissue effects remain separate evidence.
"""
from __future__ import annotations

import math
import re

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError, sha256_json

SCHEMA_VERSION = "talos.spatial-mri.proteome-atlas.v1"
CONTEXT_FIELDS = ("chains", "stoichiometry", "ligands", "cofactors", "ptms", "msa_sha256",
                  "templates", "checkpoint", "inference_settings", "ensemble_seed", "ensemble_sample")
TERMINAL_STATES = {"not_requested", "pending", "predicted", "experimental", "ambiguous",
                   "unsupported", "failed", "budget_deferred"}


def _sequence(sequence):
    if not isinstance(sequence, str) or not re.fullmatch(r"[ACDEFGHIKLMNPQRSTVWYX]+", sequence):
        raise ContractError("invalid_protein_sequence")
    return sequence


def sequence_hypotheses(record):
    """Enumerate candidate haplotypes without inventing a compound mutant protein."""
    variants = record.get("variant_ids", [])
    if len(variants) > 1 and record.get("phasing_status") == "unphased":
        return {"status": "ambiguous", "reason": "unphased",
                "candidate_haplotypes": record.get("candidate_haplotypes") or ["unresolved_haplotypes"],
                "sequence": None, "clinical_release": False}
    if record.get("isoform_status") == "ambiguous":
        return {"status": "ambiguous", "reason": "ambiguous_isoform", "sequence": None}
    return {"status": "resolved", "sequence": record.get("sequence")}


def translate_variant(reference_sequence, variant):
    """Map exact supplied protein edits, retaining unsupported translation states."""
    sequence = _sequence(reference_sequence)
    if not isinstance(variant, dict):
        raise ContractError("invalid_protein_variant")
    kind = variant.get("kind")
    if kind in {"missense", "synonymous", "stop_gained"}:
        position = variant.get("position")
        if isinstance(position, bool) or not isinstance(position, int) or not 1 <= position <= len(sequence):
            raise ContractError("invalid_residue_position")
        reference, alternate = variant.get("ref_aa"), variant.get("alt_aa")
        if not isinstance(reference, str) or not isinstance(alternate, str) or len(alternate) != 1:
            raise ContractError("invalid_residue_mapping")
        if sequence[position - 1] != reference:
            raise ContractError("reference_residue_mismatch")
        if kind == "synonymous":
            if reference != alternate:
                raise ContractError("invalid_synonymous_mapping")
            return {"status": "sequence_available", "sequence": sequence, "sequence_changed": False,
                    "residue": position, "translation_provenance": "exact_synonymous_sequence"}
        if kind == "missense" and alternate not in "ACDEFGHIKLMNPQRSTVWY":
            raise ContractError("invalid_residue_mapping")
        if kind == "stop_gained" and alternate != "*":
            raise ContractError("invalid_stop_mapping")
        edited = sequence[:position - 1] + alternate + sequence[position:]
        return {
            "status": "sequence_available", "sequence": edited if kind == "missense" else edited[:position - 1],
            "translated_sequence": edited, "sequence_changed": True, "residue": position,
            "truncated": kind == "stop_gained", "nmd_status": variant.get("nmd_status", "unknown"),
            "translation_provenance": "exact_cds_residue_mapping",
            "full_length_structure_claim": False if kind == "stop_gained" else None,
        }
    if kind in {"frameshift", "supported_splice"}:
        if variant.get("validated_cds_translation") is not True:
            return {"status": "ambiguous", "reason": "unsupported_translation", "sequence": None,
                    "nmd_status": variant.get("nmd_status", "unknown")}
        translated = _sequence(variant.get("translated_sequence"))
        return {"status": "sequence_available", "sequence": translated, "sequence_changed": True,
                "truncated": kind == "frameshift", "translation_provenance": "validated_cds_translation",
                "nmd_status": variant.get("nmd_status", "unknown")}
    return {"status": "unsupported", "reason": "unsupported_translation", "sequence": None}


def structure_context_key(sequence, context):
    """Key exact sequence and complete fold context; null legacy MSA is explicit."""
    sequence = _sequence(sequence)
    if not isinstance(context, dict) or any(field not in context for field in CONTEXT_FIELDS):
        raise ContractError("incomplete_structure_context")
    if context.get("checkpoint") is None:
        raise ContractError("missing_checkpoint")
    identity = {
        "sequence_sha256": sha256_json(sequence),
        "sequence_length": len(sequence),
        "context": {field: context[field] for field in CONTEXT_FIELDS},
    }
    return {"schema_version": SCHEMA_VERSION, "identity": identity,
            "cache_key": sha256_json(identity), "approximate_match_is_exact": False}


def exact_cache_lookup(key, entries):
    """Only exact context and independent QC can authorize reuse."""
    if not isinstance(key, dict) or not key.get("cache_key"):
        raise ContractError("invalid_structure_cache_key")
    matches = [row for row in entries if row.get("cache_key") == key["cache_key"] and row.get("qc_pass") is True]
    if matches:
        return {"decision": "reuse", "match": matches[0], "exact_sequence_context": True}
    return {"decision": "not_reusable", "match": None, "reason": "no_exact_qc_qualified_context",
            "approximate_match_is_exact": False}


def structure_qc(record, *, expected_sequence, expected_chains=None):
    """Check actual molecular correspondence independently of pLDDT."""
    if not isinstance(record, dict):
        raise ContractError("invalid_structure_record")
    expected = _sequence(expected_sequence)
    reasons = []
    try:
        observed = _sequence(record.get("output_sequence"))
    except ContractError:
        observed = ""
        reasons.append("invalid_sequence")
    if observed != expected:
        reasons.append("sequence_mismatch")
    residues = record.get("represented_residues", [])
    if (not isinstance(residues, list) or any(isinstance(value, bool) or not isinstance(value, int) or value < 1
                                               for value in residues) or len(set(residues)) != len(residues)
            or any(value > len(expected) for value in residues)):
        reasons.append("invalid_residue_mapping")
        residues = []
    if expected_chains is not None and set(record.get("chains", [])) != set(expected_chains):
        reasons.append("wrong_chain")
    if record.get("missing_domains"):
        reasons.append("missing_domain")
    if record.get("steric_clashes"):
        reasons.append("steric_clash")
    coordinates = record.get("ca_coordinates")
    if coordinates is not None:
        points = np.asarray(coordinates, dtype=np.float64)
        if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
            reasons.append("invalid_coordinates")
        elif len(points) > 1:
            distances = np.linalg.norm(points[:, None, :] - points[None, :, :], axis=-1)
            distances += np.eye(len(points)) * 1e6
            if np.any(distances < 2.5):
                reasons.append("steric_clash")
    confidence = record.get("mean_plddt")
    if confidence is not None and (isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                                   or not 0 <= confidence <= 100):
        reasons.append("invalid_confidence")
    coverage = len(set(residues)) / len(expected) if residues else 0.0
    reasons = list(dict.fromkeys(reasons))
    return {"qc_pass": not reasons and coverage == 1.0, "reasons": reasons,
            "residue_coverage": coverage, "full_length": coverage == 1.0 and "missing_domain" not in reasons,
            "confidence_does_not_override_qc": True, "origin": record.get("origin", "unknown")}


def structure_features(record):
    """Return geometry/confidence features without expression or tissue shortcuts."""
    return {
        "feature_schema": SCHEMA_VERSION,
        "geometry": {"represented_residues": len(record.get("represented_residues", [])),
                     "chains": record.get("chains", []), "ligands": record.get("ligands", [])},
        "confidence": {"mean_plddt": record.get("mean_plddt"), "pae_sha256": record.get("pae_sha256"),
                       "semantics": "structure_prediction_confidence_only"},
        "rna_abundance_effect": None, "delta_delta_g": None, "protein_abundance": None,
        "tissue_growth_effect": None, "binding_measurement": None,
        "functional_effect_requires_independent_assay": True, "clinical_release": False,
    }


def validate_affinity(record):
    """Preserve the Boltz affinity convention; do not relabel it pKd or ΔG."""
    if not isinstance(record, dict):
        raise ContractError("invalid_affinity_record")
    if record.get("endpoint") != "log10_ic50_um" or record.get("units") != "log10(IC50_uM)":
        raise ContractError("affinity_endpoint_mismatch")
    value = record.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ContractError("invalid_affinity_value")
    return {"endpoint": "log10_ic50_um", "units": "log10(IC50_uM)", "value": float(value),
            "is_pkd": False, "is_delta_g": False, "is_protein_concentration": False,
            "binding_probability_is_separate": True}


def build_atlas(requested_proteins):
    """Retain every requested protein and deduplicate exact structure contexts."""
    if not isinstance(requested_proteins, list):
        raise ContractError("invalid_protein_inventory")
    ledger = []
    cache = {}
    for index, row in enumerate(requested_proteins):
        if not isinstance(row, dict) or not row.get("protein_id") or not row.get("segment_id"):
            raise ContractError("invalid_protein_inventory_entry")
        entry = {"protein_id": row["protein_id"], "gene": row.get("gene"), "segment_id": row["segment_id"],
                 "transcript": row.get("transcript"), "haplotype": row.get("haplotype")}
        if row.get("phasing_status") == "unphased" or row.get("isoform_status") == "ambiguous":
            entry.update({"status": "ambiguous", "reason": "unphased" if row.get("phasing_status") == "unphased"
                          else "ambiguous_isoform", "cache_key": None})
        else:
            status = row.get("status", "not_requested")
            if status not in TERMINAL_STATES:
                raise ContractError("invalid_structure_status")
            entry["status"] = status
            entry["reason"] = row.get("reason")
            entry["structure_origin"] = "experimental" if status == "experimental" else "predicted" if status == "predicted" else None
            entry["experimental_method"] = row.get("experimental_method") if status == "experimental" else None
            if row.get("sequence") is not None:
                key = structure_context_key(row["sequence"], row.get("context"))
                entry["cache_key"] = key["cache_key"]
                entry["atlas_id"] = "atlas-" + key["cache_key"][:24]
                cache.setdefault(key["cache_key"], {"atlas_id": entry["atlas_id"], "segment_ids": set(),
                                                    "protein_ids": set(), "context": key})
                cache[key["cache_key"]]["segment_ids"].add(row["segment_id"])
                cache[key["cache_key"]]["protein_ids"].add(row["protein_id"])
            else:
                entry["cache_key"] = None
                entry["atlas_id"] = None
                if status in {"predicted", "experimental"}:
                    raise ContractError("structure_sequence_required")
        evidence = row.get("presence_evidence", "none")
        entry["protein_presence"] = "measured" if evidence == "protein_assay" else "inferred_from_rna" if evidence == "rna" else "unknown"
        entry["protein_abundance"] = row.get("protein_abundance") if evidence == "protein_assay" else None
        entry["clinical_release"] = False
        ledger.append(entry)
    states = {state: sum(row["status"] == state for row in ledger) for state in sorted(TERMINAL_STATES)}
    atlas = [{**row, "segment_ids": sorted(row["segment_ids"]), "protein_ids": sorted(row["protein_ids"])}
             for row in cache.values()]
    return {
        "schema_version": SCHEMA_VERSION, "requested_proteins": len(ledger),
        "ledger": ledger, "atlas": atlas, "status_counts": states,
        "inventory_denominator_preserved": len(ledger) == len(requested_proteins),
        "tissue_crystal_claim": False, "folding_completeness_is_not_biological_confidence": True,
        "clinical_release": False,
    }


def offline_fold_plan(atlas):
    """A no-spend plan; no fold is requested or represented as completed."""
    pending = [row["protein_id"] for row in atlas["ledger"] if row["status"] in {"pending", "not_requested"}]
    return {"execution_authorized": False, "remote_gpu_authorized": False,
            "planned_folds": 0, "unresolved_candidates": pending,
            "required_before_execution": ["bounded_resource_approval", "sequence_context_review", "independent_qc"],
            "gpu_seconds_consumed": 0, "paid_api_calls": 0, "clinical_release": False}
