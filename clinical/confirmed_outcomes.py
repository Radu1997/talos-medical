"""Retain only confirmed response records and observed clinical outcomes."""
from copy import deepcopy
import math


def summarize_confirmed_outcomes(assessments, outcomes):
    if not isinstance(assessments, list) or not isinstance(outcomes, list):
        raise ValueError("assessment and outcome lists required")
    assessment_ids = set()
    retained_assessments = []
    for row in assessments:
        if not isinstance(row, dict) or any(not isinstance(row.get(key), str) or not row[key] for key in ("id", "status", "confirmed_by", "method", "date", "category")):
            raise ValueError("complete assessment required")
        if row["id"] in assessment_ids:
            raise ValueError("duplicate assessment")
        assessment_ids.add(row["id"])
        if row["status"] == "final":
            retained_assessments.append(deepcopy(row))
    outcome_ids = set()
    retained_outcomes = []
    for row in outcomes:
        if not isinstance(row, dict) or any(not isinstance(row.get(key), str) or not row[key] for key in ("id", "date", "kind")) or type(row.get("observed")) is not bool:
            raise ValueError("complete outcome required")
        value = row.get("value")
        if not isinstance(value, (str, int, float)) or isinstance(value, bool) or isinstance(value, float) and not math.isfinite(value):
            raise ValueError("observed outcome value required")
        if row["id"] in outcome_ids:
            raise ValueError("duplicate outcome")
        outcome_ids.add(row["id"])
        if row["observed"]:
            retained_outcomes.append(deepcopy(row))
    return {"status": "confirmed_records_available" if retained_assessments or retained_outcomes else "unresolved",
            "confirmed_assessments": retained_assessments, "observed_outcomes": retained_outcomes,
            "outcome_inference": False, "clinical_recommendation": False}
