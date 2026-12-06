"""Pure, fail-closed planning for longitudinal mutant-protein mappings.

This module does not submit folds.  It converts strict mappings already accepted by
``build_mutant_fold_request`` into content-addressed Boltz candidates and
sequence-free timestamp links.  A link is either case-linked evidence or an
explicitly reviewed synthetic comparison; the two can never be confused.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from onkorag.integrations.mutant_fold_request import build_mutant_fold_request


DEFAULT_MODEL_VERSION = "boltz-2.2.1"
_VERSIONED_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*\.[0-9]+$")


def _canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def boltz_job_id(payload: Mapping[str, Any], model_version: str = DEFAULT_MODEL_VERSION) -> str:
    """Return the existing cohort lifecycle's content address."""
    envelope = {"boltz_payload": dict(payload), "model_version": model_version}
    return hashlib.sha256(_canonical_json(envelope).encode("utf-8")).hexdigest()[:24]


def _require_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _validate_timeline(timeline: object, case_id: str) -> list[dict[str, Any]]:
    if not isinstance(timeline, Sequence) or isinstance(timeline, (str, bytes)):
        raise ValueError(f"{case_id}: timeline must be a sequence")
    rows = [dict(row) for row in timeline if isinstance(row, Mapping)]
    if len(rows) != 10 or len(rows) != len(timeline):
        raise ValueError(f"{case_id}: timeline must contain exactly 10 mappings")
    indices = [row.get("index") for row in rows]
    if indices != list(range(10)):
        raise ValueError(f"{case_id}: timeline indices must be ordered 0 through 9")
    for row in rows:
        _require_text(row.get("timestamp"), f"{case_id}.timeline[{row['index']}].timestamp")
    return rows


def _prepared(mapping: Mapping[str, Any]) -> dict[str, Any]:
    result = build_mutant_fold_request(dict(mapping))
    if not isinstance(result, Mapping) or result.get("status") != "mutant_fold_prepared":
        reason = result.get("reason") if isinstance(result, Mapping) else "invalid_result"
        raise ValueError(f"mapping was not fold-ready: {reason}")
    payload = result.get("boltz_payload")
    provenance = result.get("provenance")
    mutation = result.get("mutation")
    if not isinstance(payload, Mapping) or not isinstance(provenance, Mapping):
        raise ValueError("prepared mapping lacks Boltz payload or provenance")
    if not isinstance(mutation, Mapping):
        raise ValueError("prepared mapping lacks exact mutation provenance")
    return dict(result)


def _public_provenance(prepared: Mapping[str, Any]) -> dict[str, Any]:
    provenance = prepared["provenance"]
    mutation = prepared["mutation"]
    required = (
        "gene",
        "transcript",
        "protein_id",
        "reference_sequence_sha256",
        "mutant_sequence_sha256",
    )
    public = {name: _require_text(provenance.get(name), f"provenance.{name}") for name in required}
    uniprot = provenance.get("uniprot")
    if uniprot is not None:
        public["uniprot"] = _require_text(uniprot, "provenance.uniprot")
    public["mutation"] = {
        name: mutation.get(name)
        for name in ("kind", "position", "residue", "reference", "alternate", "label")
        if mutation.get(name) is not None
    }
    if not public["mutation"]:
        raise ValueError("mutation provenance is empty")
    return public


def _scenario_catalog(scenarios: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    accepted: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in scenarios:
        scenario_id = _require_text(raw.get("scenario_id"), "scenario_id")
        if scenario_id in seen:
            raise ValueError(f"duplicate synthetic scenario_id: {scenario_id}")
        seen.add(scenario_id)
        if raw.get("review_status") != "approved":
            raise ValueError(f"{scenario_id}: synthetic scenario is not approved")
        review_id = _require_text(raw.get("review_id"), f"{scenario_id}.review_id")
        source_ref = _require_text(raw.get("source_ref"), f"{scenario_id}.source_ref")
        mapping = raw.get("mapping")
        if not isinstance(mapping, Mapping):
            raise ValueError(f"{scenario_id}: mapping is required")
        accepted.append(
            {
                "scenario_id": scenario_id,
                "review_id": review_id,
                "source_ref": source_ref,
                "prepared": _prepared(mapping),
            }
        )
    return sorted(accepted, key=lambda row: row["scenario_id"])


def _choose_scenario(case_id: str, scenarios: Sequence[dict[str, Any]]) -> dict[str, Any]:
    digest = hashlib.sha256(case_id.encode("utf-8")).digest()
    return scenarios[int.from_bytes(digest[:8], "big") % len(scenarios)]


def plan_timestamp_mappings(
    *,
    cases: Sequence[Mapping[str, Any]],
    verified_by_case: Mapping[str, Sequence[Mapping[str, Any]]],
    synthetic_scenarios: Sequence[Mapping[str, Any]],
    model_version: str = DEFAULT_MODEL_VERSION,
) -> dict[str, Any]:
    """Plan ten timestamp mappings per case without executing any fold.

    Verified mappings remain case-linked. Cases without one receive a stable,
    reviewed synthetic comparison mapping. Synthetic mappings are never labeled
    patient-specific or observed. Candidate payloads are emitted once per content
    address for the existing Boltz lifecycle.
    """
    model_version = _require_text(model_version, "model_version")
    catalog = _scenario_catalog(synthetic_scenarios)
    candidate_by_job: dict[str, dict[str, Any]] = {}
    job_by_sequence: dict[str, str] = {}
    links: list[dict[str, Any]] = []
    seen_cases: set[str] = set()
    verified_case_count = 0
    synthetic_case_count = 0

    for raw_case in cases:
        case_id = _require_text(raw_case.get("case_id"), "case_id")
        if case_id in seen_cases:
            raise ValueError(f"duplicate case_id: {case_id}")
        seen_cases.add(case_id)
        timeline = _validate_timeline(raw_case.get("timeline"), case_id)
        raw_verified = verified_by_case.get(case_id, ())
        if isinstance(raw_verified, (str, bytes)) or not isinstance(raw_verified, Sequence):
            raise ValueError(f"{case_id}: verified mappings must be a sequence")

        selections: list[dict[str, Any]] = []
        if raw_verified:
            verified_case_count += 1
            for mapping in raw_verified:
                if not isinstance(mapping, Mapping):
                    raise ValueError(f"{case_id}: verified mapping is malformed")
                selections.append(
                    {
                        "prepared": _prepared(mapping),
                        "basis": "verified_case_linked_mapping_carried_forward",
                        "evidence_kind": "case_linked_variant",
                        "synthetic": False,
                        "scenario": None,
                    }
                )
        else:
            if not catalog:
                raise ValueError(f"{case_id}: no verified mapping or approved synthetic scenario")
            synthetic_case_count += 1
            scenario = _choose_scenario(case_id, catalog)
            selections.append(
                {
                    "prepared": scenario["prepared"],
                    "basis": "reviewed_synthetic_altered_mapping",
                    "evidence_kind": "synthetic_comparison_only",
                    "synthetic": True,
                    "scenario": scenario,
                }
            )

        mapped_jobs: list[dict[str, Any]] = []
        for selected in selections:
            prepared = selected["prepared"]
            payload = dict(prepared["boltz_payload"])
            job_id = boltz_job_id(payload, model_version)
            provenance = _public_provenance(prepared)
            sequence_hash = provenance["mutant_sequence_sha256"]
            existing_job = job_by_sequence.setdefault(sequence_hash, job_id)
            if existing_job != job_id:
                raise ValueError("identical mutant sequence produced conflicting Boltz payload identities")
            candidate = candidate_by_job.setdefault(
                job_id,
                {
                    "job_id": job_id,
                    "model_version": model_version,
                    "boltz_payload": payload,
                    "mapping_provenance": provenance,
                    "execution_state": "not_submitted",
                    "case_ids": [],
                    "synthetic_scenario_ids": [],
                },
            )
            if case_id not in candidate["case_ids"]:
                candidate["case_ids"].append(case_id)
            scenario = selected["scenario"]
            if scenario and scenario["scenario_id"] not in candidate["synthetic_scenario_ids"]:
                candidate["synthetic_scenario_ids"].append(scenario["scenario_id"])
            mapped_jobs.append(
                {
                    "job_id": job_id,
                    "basis": selected["basis"],
                    "variant_evidence_kind": selected["evidence_kind"],
                    "synthetic": selected["synthetic"],
                    "mapping_provenance": provenance,
                    "scenario_provenance": (
                        {
                            "scenario_id": scenario["scenario_id"],
                            "review_id": scenario["review_id"],
                            "source_ref": scenario["source_ref"],
                            "review_status": "approved",
                        }
                        if scenario
                        else None
                    ),
                }
            )

        for timestamp in timeline:
            links.append(
                {
                    "case_id": case_id,
                    "index": timestamp["index"],
                    "timestamp": timestamp["timestamp"],
                    "observed_at_timestamp": False,
                    "patient_specific": bool(raw_verified),
                    "mappings": mapped_jobs,
                    "job_ids": [row["job_id"] for row in mapped_jobs],
                }
            )

    candidates = sorted(candidate_by_job.values(), key=lambda row: row["job_id"])
    for candidate in candidates:
        candidate["case_ids"].sort()
        candidate["synthetic_scenario_ids"].sort()
    return {
        "schema_version": "timestamp-mapping-plan-v1",
        "status": "planned_not_submitted",
        "model_version": model_version,
        "candidates": candidates,
        "timestamp_mappings": links,
        "summary": {
            "patient_count": len(seen_cases),
            "timestamp_link_count": len(links),
            "verified_case_count": verified_case_count,
            "synthetic_case_count": synthetic_case_count,
            "unique_fold_candidate_count": len(candidates),
            "folds_submitted": 0,
        },
        "execution_authorized": False,
    }


def _require_versioned_mapping(mapping: Mapping[str, Any], state_ref: str) -> None:
    for field in ("transcript_id", "protein_id"):
        value = _require_text(mapping.get(field), f"{state_ref}.{field}")
        if not _VERSIONED_ID.fullmatch(value):
            raise ValueError(f"{state_ref}.{field} must be an exact versioned identifier")


def _completed_by_sequence(
    completed_artifacts: Mapping[str, Mapping[str, Any]], model_version: str
) -> dict[str, dict[str, Any]]:
    by_sequence: dict[str, dict[str, Any]] = {}
    for job_id, raw in completed_artifacts.items():
        if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f]{24}", job_id):
            raise ValueError("completed artifact job id is invalid")
        if not isinstance(raw, Mapping):
            raise ValueError(f"{job_id}: completed artifact metadata is invalid")
        sequence_hash = raw.get("sequence_sha256")
        if not isinstance(sequence_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", sequence_hash):
            raise ValueError(f"{job_id}: completed artifact sequence identity is invalid")
        if raw.get("model_version") != model_version:
            continue
        artifact = _require_text(raw.get("artifact"), f"{job_id}.artifact")
        prior = by_sequence.get(sequence_hash)
        value = {"job_id": job_id, "artifact": artifact, "model_version": model_version}
        if prior is not None and prior != value:
            raise ValueError("completed artifacts conflict for one mutant sequence")
        by_sequence[sequence_hash] = value
    return by_sequence


def plan_molecular_state_folds(
    *,
    molecular_states: Sequence[Mapping[str, Any]],
    completed_artifacts: Mapping[str, Mapping[str, Any]],
    queue_limit: int = 2,
    model_version: str = DEFAULT_MODEL_VERSION,
) -> dict[str, Any]:
    """Resolve timestamp molecular states into reusable or newly eligible folds.

    Inputs must already be exact, reviewed mappings.  The returned queue is only a
    bounded *plan*; this function performs no IO and never submits a GPU job.
    A single-variant fold remains a canonical-background comparison even when the
    source state is phased or claims a complete haplotype.
    """
    model_version = _require_text(model_version, "model_version")
    if isinstance(queue_limit, bool) or not isinstance(queue_limit, int) or queue_limit < 0:
        raise ValueError("queue_limit must be a non-negative integer")
    completed = _completed_by_sequence(completed_artifacts, model_version)
    states_seen: set[tuple[str, int]] = set()
    candidates: dict[str, dict[str, Any]] = {}
    links: list[dict[str, Any]] = []

    for raw_state in molecular_states:
        if not isinstance(raw_state, Mapping):
            raise ValueError("molecular state must be a mapping")
        case_id = _require_text(raw_state.get("case_id"), "case_id")
        index = raw_state.get("index")
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index <= 9:
            raise ValueError(f"{case_id}: timestamp index must be 0 through 9")
        state_key = (case_id, index)
        if state_key in states_seen:
            raise ValueError(f"duplicate molecular state: {case_id}/{index}")
        states_seen.add(state_key)
        timestamp = _require_text(raw_state.get("timestamp"), f"{case_id}/{index}.timestamp")
        phase_status = _require_text(raw_state.get("phase_status"), f"{case_id}/{index}.phase_status")
        if phase_status not in {"phased", "unphased", "unknown_not_selected"}:
            raise ValueError(f"{case_id}/{index}: unsupported phase_status")
        complete_haplotype = raw_state.get("complete_patient_haplotype")
        if not isinstance(complete_haplotype, bool):
            raise ValueError(f"{case_id}/{index}: complete_patient_haplotype must be boolean")
        evidence_kind = _require_text(raw_state.get("evidence_kind"), f"{case_id}/{index}.evidence_kind")
        if evidence_kind not in {"case_linked_variant", "reviewed_synthetic_variant"}:
            raise ValueError(f"{case_id}/{index}: unsupported evidence_kind")
        mappings = raw_state.get("mappings")
        if not isinstance(mappings, Sequence) or isinstance(mappings, (str, bytes)):
            raise ValueError(f"{case_id}/{index}: mappings must be a sequence")

        state_mappings: list[dict[str, Any]] = []
        for ordinal, mapping in enumerate(mappings):
            state_ref = f"{case_id}/{index}.mappings[{ordinal}]"
            if not isinstance(mapping, Mapping):
                raise ValueError(f"{state_ref} must be a mapping")
            if mapping.get("verification_status") != "verified":
                raise ValueError(f"{state_ref} is not verified")
            _require_versioned_mapping(mapping, state_ref)
            prepared = _prepared(mapping)
            provenance = _public_provenance(prepared)
            payload = dict(prepared["boltz_payload"])
            job_id = boltz_job_id(payload, model_version)
            sequence_hash = provenance["mutant_sequence_sha256"]
            reuse = completed.get(sequence_hash)
            if reuse is not None and reuse["job_id"] != job_id:
                raise ValueError("completed artifact content address does not match verified sequence")
            candidate = candidates.setdefault(
                job_id,
                {
                    "job_id": job_id,
                    "model_version": model_version,
                    "sequence_sha256": sequence_hash,
                    "boltz_payload": payload,
                    "mapping_provenances": [provenance],
                    "completed_artifact": reuse,
                    "case_timestamp_refs": [],
                    "evidence_kinds": [],
                    "execution_state": "completed_reused" if reuse else "eligible_not_submitted",
                },
            )
            if candidate["sequence_sha256"] != sequence_hash:
                raise ValueError("content-address collision")
            if provenance not in candidate["mapping_provenances"]:
                candidate["mapping_provenances"].append(provenance)
            ref = {"case_id": case_id, "index": index}
            if ref not in candidate["case_timestamp_refs"]:
                candidate["case_timestamp_refs"].append(ref)
            if evidence_kind not in candidate["evidence_kinds"]:
                candidate["evidence_kinds"].append(evidence_kind)
            state_mappings.append(
                {
                    "job_id": job_id,
                    "eligibility": "completed_artifact_reused" if reuse else "new_verified_sequence",
                    "mapping_provenance": provenance,
                    "evidence_kind": evidence_kind,
                    "synthetic": evidence_kind == "reviewed_synthetic_variant",
                    "patient_specific_structure": False,
                    "represents_complete_haplotype": False,
                }
            )

        links.append(
            {
                "case_id": case_id,
                "index": index,
                "timestamp": timestamp,
                "phase_status": phase_status,
                "source_complete_patient_haplotype": complete_haplotype,
                "fold_represents_complete_haplotype": False,
                "mappings": state_mappings,
                "status": "mapped" if state_mappings else "no_verified_protein_variant",
                "limitation": (
                    "Each eligible fold is a single exact variant on its versioned canonical protein background; "
                    "phase, co-occurring variants and a complete patient haplotype are not represented."
                ),
            }
        )

    ordered = sorted(candidates.values(), key=lambda row: row["job_id"])
    for row in ordered:
        row["case_timestamp_refs"].sort(key=lambda ref: (ref["case_id"], ref["index"]))
        row["evidence_kinds"].sort()
        row["mapping_provenances"].sort(
            key=lambda provenance: (
                provenance["transcript"], provenance["protein_id"], provenance["mutation"].get("label", "")
            )
        )
    new_candidates = [row for row in ordered if row["completed_artifact"] is None]
    queue = new_candidates[:queue_limit]
    queued_ids = {row["job_id"] for row in queue}
    for row in new_candidates:
        row["queue_state"] = "planned_not_submitted" if row["job_id"] in queued_ids else "bounded_deferred"
    return {
        "schema_version": "timestamp-molecular-fold-plan-v1",
        "status": "planned_not_submitted",
        "model_version": model_version,
        "timestamp_mappings": links,
        "candidates": ordered,
        "bounded_queue": queue,
        "deferred_candidate_job_ids": [row["job_id"] for row in new_candidates[queue_limit:]],
        "summary": {
            "molecular_state_count": len(links),
            "mapped_state_count": sum(row["status"] == "mapped" for row in links),
            "completed_artifact_registry_count": len(completed_artifacts),
            "unique_sequence_count": len(ordered),
            "completed_artifact_reuse_count": sum(row["completed_artifact"] is not None for row in ordered),
            "new_verified_sequence_count": len(new_candidates),
            "bounded_queue_count": len(queue),
            "deferred_count": max(0, len(new_candidates) - len(queue)),
            "gpu_jobs_launched": 0,
        },
        "execution_authorized": False,
    }

