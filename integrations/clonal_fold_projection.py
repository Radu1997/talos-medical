"""Project synthetic clonal dynamics onto immutable completed protein folds."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any


_JOB = re.compile(r"^[0-9a-f]{24}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def project_clonal_fold_states(
    case_id: str,
    timeline: Sequence[Mapping[str, Any]],
    completed_mappings: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Return ten sequence-free, timestamp-specific clonal fold states."""
    case_id = _text(case_id, "case_id")
    if not isinstance(timeline, Sequence) or isinstance(timeline, (str, bytes)) or len(timeline) != 10:
        raise ValueError("timeline must contain exactly ten states")
    registry: dict[tuple[str, str], dict[str, Any]] = {}
    for raw in completed_mappings:
        if not isinstance(raw, Mapping):
            raise ValueError("completed mapping is invalid")
        job_id = raw.get("job_id")
        gene = _text(raw.get("gene"), "completed gene")
        mutation = raw.get("mutation")
        if not isinstance(mutation, Mapping):
            raise ValueError("completed mutation is invalid")
        label = _text(mutation.get("label"), "completed mutation label")
        mutant_hash = raw.get("mutant_sequence_sha256")
        if not isinstance(job_id, str) or not _JOB.fullmatch(job_id):
            raise ValueError("completed job id is invalid")
        if not isinstance(mutant_hash, str) or not _DIGEST.fullmatch(mutant_hash):
            raise ValueError("completed sequence identity is invalid")
        key = (gene, label)
        value = {
            "job_id": job_id,
            "gene": gene,
            "mutation": {name: mutation[name] for name in ("residue", "reference", "alternate", "label") if name in mutation},
            "transcript": _text(raw.get("transcript"), "completed transcript"),
            "protein_id": _text(raw.get("protein_id"), "completed protein_id"),
            "uniprot": _text(raw.get("uniprot"), "completed uniprot"),
            "reference_sequence_sha256": _text(raw.get("reference_sequence_sha256"), "reference sequence identity"),
            "mutant_sequence_sha256": mutant_hash,
        }
        prior = registry.get(key)
        if prior is not None and prior != value:
            raise ValueError("one variant identity resolves to conflicting completed sequences")
        registry[key] = value

    identity_by_variant: dict[str, tuple[str, str]] = {}
    outputs = []
    previous_active_jobs: tuple[str, ...] = ()
    for expected_index, point in enumerate(timeline):
        if not isinstance(point, Mapping) or point.get("index") != expected_index:
            raise ValueError("timeline indices must be ordered 0 through 9")
        molecular = point.get("molecular_state")
        if not isinstance(molecular, Mapping) or not isinstance(molecular.get("variants"), list):
            raise ValueError("molecular state variants are missing")
        variants = []
        active_jobs = []
        unresolved_active = 0
        for raw_variant in molecular["variants"]:
            if not isinstance(raw_variant, Mapping):
                raise ValueError("molecular variant is invalid")
            variant_id = _text(raw_variant.get("id"), "variant id")
            gene = _text(raw_variant.get("gene"), "variant gene")
            mutation_value = raw_variant.get("mutation")
            mutation = mutation_value.strip() if isinstance(mutation_value, str) and mutation_value.strip() else None
            identity = (gene, mutation)
            prior_identity = identity_by_variant.setdefault(variant_id, identity)
            if prior_identity != identity:
                raise ValueError("variant identity changed across timestamps")
            present = raw_variant.get("present_in_scenario") is True
            clone_fraction = raw_variant.get("clone_fraction")
            if clone_fraction is not None and (
                isinstance(clone_fraction, bool)
                or not isinstance(clone_fraction, (int, float))
                or not 0 <= clone_fraction <= 1
            ):
                raise ValueError("clone_fraction must be unavailable or within zero and one")
            completed = registry.get(identity) if mutation is not None else None
            if not present:
                structural_status = "inactive_at_timestamp"
            elif completed is None:
                structural_status = "unresolved_exact_sequence"
                unresolved_active += 1
            else:
                structural_status = "completed_artifact_reused"
                if completed["job_id"] not in active_jobs:
                    active_jobs.append(completed["job_id"])
            row = {
                "variant_id": variant_id,
                "gene": gene,
                "mutation_label": mutation,
                "present_in_scenario": present,
                "clone_fraction": clone_fraction,
                "clone_fraction_status": raw_variant.get("clone_fraction_status"),
                "structural_status": structural_status,
                "synthetic": raw_variant.get("synthetic") is True,
                "observed_at_timestamp": False,
                "sequence_morphed": False,
            }
            if completed is not None and present:
                row["mapping_summary"] = {
                    **completed,
                    "eligibility": "completed_artifact_reused",
                    "evidence_kind": "reviewed_synthetic_variant",
                    "synthetic": True,
                    "patient_specific_structure": False,
                    "represents_complete_haplotype": False,
                    "clone_fraction": clone_fraction,
                    "clonal_status": "active",
                }
            variants.append(row)
        active_key = tuple(sorted(active_jobs))
        events = molecular.get("events")
        if not isinstance(events, list):
            raise ValueError("molecular events must be a list")
        progression_labels = sorted({event.get("type") for event in events if isinstance(event, Mapping) and isinstance(event.get("type"), str)})
        outputs.append({
            "case_id": case_id,
            "index": expected_index,
            "timestamp": _text(point.get("timestamp"), "timestamp"),
            "basis": "synthetic_clonal_dynamics_exact_completed_folds_only",
            "mapping_status": ("completed_artifact_reused" if active_jobs else "no_verified_protein_variant"),
            "job_ids": active_jobs,
            "mapping_summaries": [variant["mapping_summary"] for variant in variants if "mapping_summary" in variant],
            "clonal_variants": variants,
            "active_clone_count": sum(variant["present_in_scenario"] for variant in variants),
            "unresolved_active_clone_count": unresolved_active,
            "structural_state_changed_from_previous": expected_index > 0 and active_key != previous_active_jobs,
            "treatment_phase": molecular.get("treatment_phase"),
            "treatment_administered": False,
            "progression_labels": progression_labels,
            "phase_status": molecular.get("phase_status") or "unknown_not_selected",
            "source_complete_patient_haplotype": molecular.get("complete_patient_haplotype") is True,
            "fold_represents_complete_haplotype": False,
            "observed_at_timestamp": False,
            "patient_specific": False,
            "interpretation": "Clone fractions and progression labels are synthetic timestamp state; each structure reuses one immutable exact completed sequence and genuine stored uncertainty.",
        })
        previous_active_jobs = active_key
    return outputs


def project_clonal_folds(states, registry):
    """Compatibility projection for the explicitly assumed dominant-clone demo."""
    if not isinstance(states, list) or not isinstance(registry, dict):
        raise TypeError("states and registry must be list/dict")
    seen = set()
    rows = []
    for state in states:
        if not isinstance(state, dict):
            raise TypeError("state must be a dict")
        index, clone = state.get("index"), state.get("dominant_clone")
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= 9 or index in seen:
            raise ValueError("timestamp index is invalid or duplicated")
        seen.add(index)
        if not isinstance(clone, str) or not clone or clone not in registry:
            raise ValueError("dominant clone is unresolved")
        entry = registry[clone]
        if not isinstance(entry, dict) or entry.get("status") != "completed" or "sequence" in entry:
            raise ValueError("dominant clone does not reference a safe completed fold")
        job_id, gene, mutation = entry.get("job_id"), entry.get("gene"), entry.get("mutation")
        if not isinstance(job_id, str) or _JOB.fullmatch(job_id) is None:
            raise ValueError("job id is invalid")
        if not isinstance(gene, str) or not gene or not isinstance(mutation, str) or not mutation:
            raise ValueError("fold identity is incomplete")
        rows.append({"index": index, "dominant_clone": clone, "job_ids": [job_id], "gene": gene,
                     "mutation": mutation, "status": "completed",
                     "basis": "dominant_synthetic_clone_completed_artifact",
                     "observed_at_timestamp": False, "patient_specific": False,
                     "sequence_included": False, "submission_required": False})
    return rows

