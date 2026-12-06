"""Publish the CellGemma candidate status without claiming a specimen feature."""
from __future__ import annotations

from pathlib import Path

from onkorag.research.atomic_io import write_json
from onkorag.workflows.bridge_store import read_json


def publish(status_path, eligibility_path, trajectory_key, out, *, patient_audit=None,
            reference_receipt=None, decoder=None, tokenizer_path=None):
    status = read_json(Path(status_path))
    eligibility = read_json(Path(eligibility_path))
    if status.get("clinical_release") is not False or eligibility.get("clinical_release") is not False:
        raise ValueError("Expected research-only CellGemma evidence")
    eligible = status.get("eligible_patients", 0)
    if patient_audit is not None:
        audit = read_json(Path(patient_audit))
        rows = audit["patients"]
        eligible = sum(row["eligible"] is True for row in rows)
        if (audit.get("clinical_release") is not False or audit["counts"]["eligible"] != eligible
                or len({row["patient_id"] for row in rows}) != len(rows)
                or len(rows) != eligibility["funnel"]["measured_patients"] or audit["counts"]["patients"] != len(rows)):
            raise ValueError("Patient eligibility audit does not match the cohort")
    payload = {
        "schema_version": 1, "clinical_release": False,
        "arm": "cellgemma",
        "status": "awaiting_evidence",
        "snapshot": status.get("snapshot"),
        "reference_replay": status.get("reference_replay"),
        "condition_support": status.get("condition_support"),
        "feature": status.get("feature"),
        "prompt_reference_id": status.get("prompt_reference_id"),
        "prompt_sha256": status.get("prompt_sha256"),
        "prompt_token_ids_sha256": status.get("prompt_token_ids_sha256"),
        "stop_reason": status.get("stop_reason"),
        "generated_token_count": status.get("generated_token_count"),
        "specimen_feature": status.get("specimen_feature"),
        "regimen_feature": status.get("regimen_feature"),
        "trajectory_stage": trajectory_key,
        "eligible_patients": eligible,
        "held_out_comparison_open": False,
        "reasons": [
            "no supported I-SPY CellGemma condition",
            "no specimen has a Tahoe-compatible baseline assay and documented intervention",
            "regimen-level feature would be constant in the 22 training patients",
        ] if eligible == 0 else ["awaiting locked patient-level forecast evaluation"],
        "coverage": {"measured_patients": eligibility["funnel"]["measured_patients"],
                     "rna_matched": eligibility["funnel"]["matched_rna_patients"],
                     "strict_eligible": eligibility["funnel"]["strict_day_zero_eligible"],
                     "retrospective_held_out": eligibility["funnel"]["retrospective_evaluable_held_out"]},
    }
    if reference_receipt is not None:
        from .cellgemma_reference import reference_evidence

        reference = reference_evidence(reference_receipt, decoder / "controls_sample.json", decoder,
                                       tokenizer_path=tokenizer_path)
        payload["reference_evidence"] = reference
        # Top-level prompt fields describe the audited next-run prompt; the
        # receipt's historical prompt remains in reference_evidence.
        payload["executed_prompt_sha256"] = reference["executed_prompt_sha256"]
        payload["executed_prompt_token_ids_sha256"] = reference["prompt_token_ids_sha256"]
        payload["stop_reason"] = reference["stop_reason"]
        payload["generated_token_count"] = reference["generated_token_count"]
        payload["reference_replay"] = reference["status"]
        if reference["status"] == "incomplete_reference" and reference["stop_reason"] == "max_new_tokens":
            payload["reference_replay"] = "completed_max_new_tokens"
    write_json(Path(out) / "cellgemma-forecast.json", payload)
    return payload
