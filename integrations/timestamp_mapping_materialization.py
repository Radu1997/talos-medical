"""Reconcile a legacy timestamp-fold index into exact sequence-free mappings."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from onkorag.integrations.timestamp_mapping_projection import project_timestamp_mapping_index


_JOB = re.compile(r"^[0-9a-f]{24}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_VERSIONED = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*\.[0-9]+$")


def reconcile_timestamp_mapping_projection(
    legacy_index: Mapping[str, Any],
    completed_artifacts: Mapping[str, Mapping[str, Any]],
    *,
    expected_patients: int = 128,
    expected_states: int = 1280,
) -> dict[str, Any]:
    """Return a v2 projection; unversioned artifacts remain unresolved."""
    if not isinstance(legacy_index, Mapping):
        raise ValueError("legacy index must be a mapping")
    rows = legacy_index.get("timestamp_folds")
    if not isinstance(rows, list):
        raise ValueError("legacy timestamp rows are missing")
    exact: dict[str, dict[str, Any]] = {}
    excluded_unversioned: set[str] = set()
    for job_id, artifact in completed_artifacts.items():
        if not isinstance(job_id, str) or not _JOB.fullmatch(job_id) or not isinstance(artifact, Mapping):
            raise ValueError("completed artifact registry is invalid")
        if artifact.get("job_id") != job_id or artifact.get("status") != "completed":
            continue
        provenance = artifact.get("provenance")
        mutation = artifact.get("mutation")
        if not isinstance(provenance, Mapping) or not isinstance(mutation, Mapping):
            continue
        transcript = provenance.get("transcript")
        protein_id = provenance.get("protein_id")
        if not isinstance(transcript, str) or not _VERSIONED.fullmatch(transcript) or not isinstance(protein_id, str) or not _VERSIONED.fullmatch(protein_id):
            excluded_unversioned.add(job_id)
            continue
        reference_hash = provenance.get("reference_sequence_sha256")
        mutant_hash = provenance.get("mutant_sequence_sha256")
        if not isinstance(reference_hash, str) or not _DIGEST.fullmatch(reference_hash) or not isinstance(mutant_hash, str) or not _DIGEST.fullmatch(mutant_hash):
            continue
        if not all(isinstance(provenance.get(key), str) and provenance.get(key) for key in ("gene", "uniprot")):
            continue
        exact[job_id] = {
            "job_id": job_id,
            "sequence_sha256": mutant_hash,
            "model_version": artifact.get("model_version", "boltz-2.2.1"),
            "mapping_provenance": {
                "gene": provenance["gene"],
                "transcript": transcript,
                "protein_id": protein_id,
                "uniprot": provenance["uniprot"],
                "reference_sequence_sha256": reference_hash,
                "mutant_sequence_sha256": mutant_hash,
                "mutation": {key: mutation[key] for key in ("residue", "reference", "alternate", "label") if key in mutation},
            },
            "artifact": artifact.get("artifact") or f"data/mutant-fold-jobs/{job_id}/result.json",
        }
    plan_rows = []
    referenced: set[str] = set()
    excluded_state_count = 0
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("legacy timestamp row is invalid")
        mappings = []
        legacy_jobs = row.get("job_ids")
        if not isinstance(legacy_jobs, list):
            raise ValueError("legacy timestamp job_ids must be a list")
        for job_id in legacy_jobs:
            candidate = exact.get(job_id)
            if candidate is None:
                continue
            referenced.add(job_id)
            mappings.append({
                "job_id": job_id,
                "eligibility": "completed_artifact_reused",
                "mapping_provenance": candidate["mapping_provenance"],
                "evidence_kind": ("reviewed_synthetic_variant" if row.get("synthetic") is True else "case_linked_variant"),
                "synthetic": row.get("synthetic") is True,
                "patient_specific_structure": False,
                "represents_complete_haplotype": False,
            })
        if legacy_jobs and not mappings:
            excluded_state_count += 1
        plan_rows.append({
            "case_id": row.get("case_id"),
            "index": row.get("index"),
            "timestamp": row.get("timestamp"),
            "phase_status": row.get("phase_status") or "unknown_not_selected",
            "source_complete_patient_haplotype": row.get("complete_patient_haplotype") is True,
            "limitation": "Only exact versioned single-variant mappings are eligible; phase, co-occurring variants and complete haplotype remain unresolved.",
            "mappings": mappings,
        })
    candidates = [{
        "job_id": job_id,
        "sequence_sha256": exact[job_id]["sequence_sha256"],
        "model_version": exact[job_id]["model_version"],
        "completed_artifact": {"artifact": exact[job_id]["artifact"]},
        "execution_state": "completed_reused",
    } for job_id in sorted(referenced)]
    plan = {
        "schema_version": "timestamp-molecular-fold-plan-v1",
        "execution_authorized": False,
        "candidates": candidates,
        "timestamp_mappings": plan_rows,
        "bounded_queue": [],
        "deferred_candidate_job_ids": [],
    }
    output = project_timestamp_mapping_index(
        plan, expected_patients=expected_patients, expected_states=expected_states
    )
    output["mapping_audit"].update({
        "completed_artifacts_examined": len(completed_artifacts),
        "exact_versioned_artifacts_reused": len(referenced),
        "unversioned_artifacts_excluded": len(excluded_unversioned),
        "states_unresolved_due_to_nonexact_artifact": excluded_state_count,
    })
    output["provenance"]["legacy_timestamp_fold_index_reconciled"] = True
    return output

