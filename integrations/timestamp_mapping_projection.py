"""Sequence-free projection of molecular fold plans into the live timestamp view."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any


_JOB_ID = re.compile(r"^[0-9a-f]{24}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _public_mapping(row: Mapping[str, Any]) -> dict[str, Any]:
    job_id = row.get("job_id")
    if not isinstance(job_id, str) or not _JOB_ID.fullmatch(job_id):
        raise ValueError("mapping job_id is invalid")
    provenance = row.get("mapping_provenance")
    if not isinstance(provenance, Mapping):
        raise ValueError("mapping provenance is missing")
    reference_hash = provenance.get("reference_sequence_sha256")
    mutant_hash = provenance.get("mutant_sequence_sha256")
    if not isinstance(reference_hash, str) or not _DIGEST.fullmatch(reference_hash):
        raise ValueError("reference sequence identity is invalid")
    if not isinstance(mutant_hash, str) or not _DIGEST.fullmatch(mutant_hash):
        raise ValueError("mutant sequence identity is invalid")
    mutation = provenance.get("mutation")
    if not isinstance(mutation, Mapping):
        raise ValueError("mutation provenance is missing")
    public_mutation = {
        key: mutation[key]
        for key in ("residue", "position", "reference", "alternate", "label", "kind")
        if key in mutation and isinstance(mutation[key], (str, int)) and not isinstance(mutation[key], bool)
    }
    if not public_mutation:
        raise ValueError("mutation provenance is empty")
    eligibility = row.get("eligibility")
    if eligibility not in {"completed_artifact_reused", "new_verified_sequence"}:
        raise ValueError("mapping eligibility is invalid")
    return {
        "job_id": job_id,
        "eligibility": eligibility,
        "gene": _text(provenance.get("gene"), "gene"),
        "transcript": _text(provenance.get("transcript"), "transcript"),
        "protein_id": _text(provenance.get("protein_id"), "protein_id"),
        "uniprot": _text(provenance.get("uniprot"), "uniprot"),
        "mutation": public_mutation,
        "reference_sequence_sha256": reference_hash,
        "mutant_sequence_sha256": mutant_hash,
        "evidence_kind": _text(row.get("evidence_kind"), "evidence_kind"),
        "synthetic": row.get("synthetic") is True,
        "patient_specific_structure": False,
        "represents_complete_haplotype": False,
    }


def project_timestamp_mapping_index(
    plan: Mapping[str, Any], *, expected_patients: int = 128, expected_states: int = 1280
) -> dict[str, Any]:
    """Build the sequence-free live-view index and a strict coverage audit."""
    if not isinstance(plan, Mapping) or plan.get("schema_version") != "timestamp-molecular-fold-plan-v1":
        raise ValueError("unsupported molecular fold plan")
    if plan.get("execution_authorized") is not False:
        raise ValueError("fold plan must remain non-executing")
    if isinstance(expected_patients, bool) or not isinstance(expected_patients, int) or expected_patients < 1:
        raise ValueError("expected_patients is invalid")
    if isinstance(expected_states, bool) or not isinstance(expected_states, int) or expected_states < 1:
        raise ValueError("expected_states is invalid")
    candidates = plan.get("candidates")
    links = plan.get("timestamp_mappings")
    if not isinstance(candidates, list) or not isinstance(links, list):
        raise ValueError("plan candidates and timestamp mappings must be lists")
    candidate_by_job: dict[str, Mapping[str, Any]] = {}
    job_by_sequence: dict[str, str] = {}
    for candidate in candidates:
        if not isinstance(candidate, Mapping):
            raise ValueError("candidate is invalid")
        job_id = candidate.get("job_id")
        if not isinstance(job_id, str) or not _JOB_ID.fullmatch(job_id) or job_id in candidate_by_job:
            raise ValueError("candidate content identity is invalid or duplicated")
        sequence_hash = candidate.get("sequence_sha256")
        if not isinstance(sequence_hash, str) or not _DIGEST.fullmatch(sequence_hash):
            raise ValueError("candidate sequence content identity is invalid")
        prior_job = job_by_sequence.setdefault(sequence_hash, job_id)
        if prior_job != job_id:
            raise ValueError("candidate sequences are not content-deduplicated")
        candidate_by_job[job_id] = candidate

    public_rows: list[dict[str, Any]] = []
    state_keys: set[tuple[str, int]] = set()
    case_indices: dict[str, set[int]] = {}
    unresolved = completed = new = 0
    referenced_jobs: set[str] = set()
    for link in links:
        if not isinstance(link, Mapping):
            raise ValueError("timestamp mapping is invalid")
        case_id = _text(link.get("case_id"), "case_id")
        index = link.get("index")
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= 9:
            raise ValueError("timestamp index is invalid")
        key = (case_id, index)
        if key in state_keys:
            raise ValueError("duplicate patient timestamp mapping")
        state_keys.add(key)
        case_indices.setdefault(case_id, set()).add(index)
        mappings = link.get("mappings")
        if not isinstance(mappings, list):
            raise ValueError("timestamp mappings list is invalid")
        public_mappings = [_public_mapping(row) for row in mappings if isinstance(row, Mapping)]
        if len(public_mappings) != len(mappings):
            raise ValueError("timestamp mapping entry is invalid")
        job_ids = []
        eligibility_counts = {"completed_artifact_reused": 0, "new_verified_sequence": 0}
        for mapping in public_mappings:
            job_id = mapping["job_id"]
            if job_id not in candidate_by_job:
                raise ValueError("timestamp mapping references an unknown candidate")
            if mapping["mutant_sequence_sha256"] != candidate_by_job[job_id]["sequence_sha256"]:
                raise ValueError("timestamp mapping sequence identity conflicts with candidate")
            if job_id not in job_ids:
                job_ids.append(job_id)
            referenced_jobs.add(job_id)
            eligibility_counts[mapping["eligibility"]] += 1
        if not public_mappings:
            mapping_status = "no_verified_protein_variant"
            unresolved += 1
        elif eligibility_counts["new_verified_sequence"]:
            mapping_status = "new_verified_fold_eligible"
            new += 1
        else:
            mapping_status = "completed_artifact_reused"
            completed += 1
        public_rows.append(
            {
                "case_id": case_id,
                "index": index,
                "timestamp": _text(link.get("timestamp"), "timestamp"),
                "basis": "exact_versioned_timestamp_molecular_mapping",
                "mapping_status": mapping_status,
                "mapping_count": len(public_mappings),
                "mapping_summaries": public_mappings,
                "job_ids": job_ids,
                "eligibility_counts": eligibility_counts,
                "phase_status": _text(link.get("phase_status"), "phase_status"),
                "source_complete_patient_haplotype": link.get("source_complete_patient_haplotype") is True,
                "fold_represents_complete_haplotype": False,
                "observed_at_timestamp": False,
                "patient_specific": False,
                "interpretation": _text(link.get("limitation"), "limitation"),
            }
        )

    if len(state_keys) != expected_states or len(case_indices) != expected_patients:
        raise ValueError("timestamp molecular mapping coverage incomplete")
    if any(indices != set(range(10)) for indices in case_indices.values()):
        raise ValueError("each patient must have exactly timestamp indices 0 through 9")
    if set(candidate_by_job) != referenced_jobs:
        raise ValueError("candidate registry contains unreferenced or missing content identities")
    public_rows.sort(key=lambda row: (row["case_id"], row["index"]))
    audit = {
        "status": "valid",
        "patients": len(case_indices),
        "states": len(public_rows),
        "completed_reuse_states": completed,
        "new_verified_eligible_states": new,
        "empty_or_unresolved_states": unresolved,
        "unique_content_candidates": len(candidate_by_job),
        "bounded_queue_count": len(plan.get("bounded_queue") or []),
        "deferred_count": len(plan.get("deferred_candidate_job_ids") or []),
        "sequences_included": False,
        "gpu_jobs_launched": 0,
    }
    return {
        "schema_version": "timestamp-fold-index-v2",
        "timestamp_folds": public_rows,
        "mapping_audit": audit,
        "provenance": {
            "source_plan": "timestamp-molecular-fold-plan-v1",
            "sequence_free_projection": True,
            "patient_facts_modified": False,
            "gpu_jobs_launched": 0,
        },
    }

