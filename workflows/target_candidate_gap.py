"""Check whether a patient's selected target has a candidate in the library."""
from __future__ import annotations

CANDIDATE_TARGETS = {"TUBB", "TUBB1", "MTOR", "ESR1", "ERBB2", "BRCA1"}


def assess(targets, candidate_targets=None):
    candidate_targets = set(candidate_targets or CANDIDATE_TARGETS)
    if not targets:
        return {"status": "no_target", "abstain": True, "reason": "no patient target ranking"}
    top = targets[0]["gene"]
    matched = top in candidate_targets
    return {
        "status": "matched" if matched else "no_candidate_for_target",
        "top_target": top,
        "candidate_targets": sorted(candidate_targets),
        "matched": matched,
        "abstain": not matched,
        "reason": None if matched else f"no candidate in library targets {top}",
    }
