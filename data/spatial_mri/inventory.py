"""Source inventory and explicit data-readiness decisions."""
from __future__ import annotations

from .contract import SCHEMA_VERSION, validate_source


def readiness_report(sources, eligibility, *, missing_fields=()):
    validated = [validate_source(source) for source in sources]
    eligible = [row for row in eligibility if row.get("eligible_tasks")]
    exclusions = [
        {"task": row.get("task"), "reasons": row.get("reasons", [])}
        for row in eligibility if not row.get("eligible_tasks")
    ]
    research_rights = bool(validated) and all("research" in row["permitted_uses"] for row in validated)
    identity_reasons = sorted({reason for row in eligibility for reason in row.get("reasons", [])
                               if reason.startswith(("unknown_", "missing_"))
                               or reason.endswith(("_mismatch", "_pointers"))})
    if not validated:
        g0 = {"status": "blocked", "reasons": ["no_sources"]}
    elif not research_rights:
        g0 = {"status": "blocked", "reasons": ["rights_not_established"]}
    elif not eligible:
        g0 = {"status": "blocked", "reasons": identity_reasons or ["no_traceable_linked_records"]}
    elif identity_reasons:
        g0 = {"status": "blocked", "reasons": identity_reasons}
    else:
        g0 = {"status": "passed", "reasons": []}
    g1 = {"status": "ready" if eligible and g0["status"] == "passed" else "blocked",
          "reasons": [] if eligible and g0["status"] == "passed" else ["insufficient_paired_patients"]}
    return {
        "schema_version": SCHEMA_VERSION, "status": "ready" if g1["status"] == "ready" else "blocked",
        "g0_identity_and_rights": g0, "g1_spatial_measurement": g1,
        "sources": validated, "eligible_observations": len(eligible),
        "exclusions": exclusions, "missing_fields": sorted(set(missing_fields)),
        "biological_validation": "not_run", "clinical_release": False,
    }
