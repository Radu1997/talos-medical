"""Evidence-driven CellGemma specimen eligibility rules."""
from __future__ import annotations

REQUIRED = (
    "timing_individually_verified",
    "result_available_at_cutoff",
    "intervention_supported",
    "assay_tahoe_compatible",
    "gene_axis_exact",
    "normalization_tahoe",
    "finite_nonnegative_vector",
    "assay_provenance",
)


def evaluate(record):
    missing = [name for name in REQUIRED if record.get(name) is not True]
    return {"eligible": not missing, "reason_codes": missing}
