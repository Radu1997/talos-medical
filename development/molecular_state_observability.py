"""Identifier-free read-only molecular-state status for local observability."""
from __future__ import annotations

import json


RELATIVE_PATH = "experiments/evidence-variants-longitudinal/molecular-state-live-summary.json"
SAFE_FIELDS = (
    "status", "patients", "timestamps", "molecular_states", "minimum_variants_per_state",
    "molecular_variant_states", "molecular_events", "protein_abundance_states",
    "gene_expression_measurements", "careplan_proposal_indices",
    "administered_therapy_inferred", "temporal_states_observed", "patient_facts_modified",
    "source_resources_preserved", "gpu_jobs_launched", "external_requests",
)


def load_molecular_state_summary(root):
    path = root / RELATIVE_PATH
    if not path.is_file():
        return {"status": "unavailable", "reason": "molecular_state_summary_not_materialized"}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {"status": "unavailable", "reason": "molecular_state_summary_invalid"}
    required = {
        "status": "valid", "patients": 128, "timestamps": 1280, "molecular_states": 1280,
        "minimum_variants_per_state": 2, "careplan_proposal_indices": [3, 7],
        "administered_therapy_inferred": False, "temporal_states_observed": False,
        "patient_facts_modified": False, "gpu_jobs_launched": 0, "external_requests": 0,
    }
    if any(value.get(key) != expected for key, expected in required.items()):
        return {"status": "unavailable", "reason": "molecular_state_summary_failed_validation"}
    integer_fields = (
        "molecular_variant_states", "molecular_events", "protein_abundance_states",
        "gene_expression_measurements", "source_resources_preserved",
    )
    if any(isinstance(value.get(key), bool) or not isinstance(value.get(key), int) or value[key] < 0 for key in integer_fields):
        return {"status": "unavailable", "reason": "molecular_state_summary_failed_validation"}
    if value["molecular_variant_states"] < value["timestamps"] * value["minimum_variants_per_state"]:
        return {"status": "unavailable", "reason": "molecular_state_summary_incomplete"}
    return {key: value[key] for key in SAFE_FIELDS}
