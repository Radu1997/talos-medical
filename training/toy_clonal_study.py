"""Analysis-ready, non-causal toy-study join for clonal and structural states."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any


def build_toy_clonal_study(
    timestamp_rows: Sequence[Mapping[str, Any]],
    arm_assignments: Sequence[Mapping[str, Any]],
    protocol_id: str,
) -> dict[str, Any]:
    if not isinstance(protocol_id, str) or not protocol_id.strip():
        raise ValueError("protocol_id is required")
    assignments = {}
    arms = set()
    for row in arm_assignments:
        if not isinstance(row, Mapping):
            raise ValueError("arm assignment is invalid")
        case_id, arm = row.get("case_id"), row.get("arm")
        if not isinstance(case_id, str) or not case_id or not isinstance(arm, str) or not arm:
            raise ValueError("arm assignment identity is invalid")
        if case_id in assignments:
            raise ValueError("duplicate arm assignment")
        if row.get("provenance") != "synthetic_protocol_assignment":
            raise ValueError("arm assignment provenance is invalid")
        assignments[case_id] = arm
        arms.add(arm)
    if len(arms) < 2:
        raise ValueError("at least two synthetic study arms are required")
    by_case = {}
    content_jobs = {}
    for row in timestamp_rows:
        if not isinstance(row, Mapping):
            raise ValueError("timestamp row is invalid")
        case_id, index = row.get("case_id"), row.get("index")
        if (
            case_id not in assignments
            or isinstance(index, bool)
            or not isinstance(index, int)
            or not 0 <= index <= 9
        ):
            raise ValueError("timestamp row is not assigned or indexed")
        by_case.setdefault(case_id, {})[index] = row
        for mapping in row.get("mapping_summaries", []):
            job, digest = mapping.get("job_id"), mapping.get("mutant_sequence_sha256")
            if not isinstance(job, str) or len(job) != 24 or not isinstance(digest, str) or len(digest) != 64:
                raise ValueError("fold content provenance is invalid")
            prior = content_jobs.setdefault(job, digest)
            if prior != digest:
                raise ValueError("fold content provenance conflicts")
    if set(by_case) != set(assignments) or any(set(rows) != set(range(10)) for rows in by_case.values()):
        raise ValueError("every assigned patient requires ten timestamp states")

    patient_rows = []
    for case_id in sorted(assignments):
        rows = by_case[case_id]

        def burden(index):
            values = [
                variant.get("clone_fraction")
                for variant in rows[index].get("clonal_variants", [])
                if variant.get("present_in_scenario") is True
            ]
            return (
                sum(values)
                if values
                and all(isinstance(value, (int, float)) and not isinstance(value, bool) for value in values)
                else None
            )

        before, after = burden(2), burden(6)
        jobs = sorted({job for row in rows.values() for job in row.get("job_ids", [])})
        patient_rows.append(
            {
                "case_id": case_id,
                "arm": assignments[case_id],
                "arm_provenance": "synthetic_protocol_assignment",
                "endpoints": {
                    "synthetic_clone_burden_change_t2_to_t6": (
                        after - before if before is not None and after is not None else None
                    ),
                    "active_clone_count_t9": rows[9].get("active_clone_count"),
                    "structural_state_change_count": sum(
                        row.get("structural_state_changed_from_previous") is True for row in rows.values()
                    ),
                    "completed_fold_state_count": sum(bool(row.get("job_ids")) for row in rows.values()),
                    "unresolved_active_clone_state_count": sum(
                        (row.get("unresolved_active_clone_count") or 0) > 0 for row in rows.values()
                    ),
                },
                "fold_provenance": [
                    {"job_id": job, "mutant_sequence_sha256": content_jobs[job]} for job in jobs
                ],
                "treatment_administered": False,
                "causal_outcome": False,
            }
        )
    arm_summary = []
    for arm in sorted(arms):
        members = [row for row in patient_rows if row["arm"] == arm]
        arm_summary.append(
            {
                "arm": arm,
                "patients": len(members),
                "endpoint_availability": {
                    name: sum(row["endpoints"][name] is not None for row in members)
                    for name in members[0]["endpoints"]
                },
            }
        )
    payload_hash = hashlib.sha256(
        json.dumps(patient_rows, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return {
        "schema_version": "toy-clonal-study-v1",
        "protocol_id": protocol_id,
        "analysis_rows": patient_rows,
        "arm_summary": arm_summary,
        "dataset_sha256": payload_hash,
        "fold_content_deduplicated": True,
        "treatment_administered": False,
        "causal_claim": False,
        "interpretation": "Synthetic arm-stratified descriptive endpoints only; careplan proposals and clone trajectories do not establish treatment exposure, response or causality.",
    }
