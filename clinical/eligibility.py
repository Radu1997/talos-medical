"""Conservative, citation-traceable therapy eligibility and ranking.

Only structured evidence is evaluated. Free-text impressions are never converted into
eligibility criteria, and a medication/dose is reported only when explicitly sourced.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any


@dataclass(frozen=True)
class Criterion:
    id: str
    field: str
    operator: str
    value: Any
    polarity: str  # required | exclusionary
    source_id: str
    exact_passage: str


@dataclass(frozen=True)
class RegimenDetails:
    drug: str | None = None
    dose: str | None = None
    route: str | None = None
    schedule: str | None = None
    duration: str | None = None
    source_id: str | None = None
    exact_passage: str | None = None


@dataclass
class CriterionResult:
    criterion: dict
    status: str  # met | unmet | unknown
    patient_facts: list[dict] = field(default_factory=list)
    reason: str = ""


def _facts(patient_state: dict, field_name: str) -> list[dict]:
    return [x for x in patient_state.get("facts", []) if x.get("field") == field_name]


def evaluate_criterion(criterion: Criterion, patient_state: dict) -> CriterionResult:
    matches = _facts(patient_state, criterion.field)
    usable = [
        x for x in matches if x.get("status") != "absent" and not x.get("stale") and not x.get("conflict")
    ]
    if not usable:
        reason = (
            "contradictory patient findings"
            if any(x.get("conflict") for x in matches)
            else (
                "patient finding is stale"
                if any(x.get("stale") for x in matches)
                else "required patient finding is absent"
            )
        )
        return CriterionResult(asdict(criterion), "unknown", matches, reason)
    observed = str(usable[-1].get("value", "")).strip().casefold()
    expected = str(criterion.value).strip().casefold()
    op = criterion.operator
    try:
        if op in ("eq", "equals"):
            ok = observed == expected
        elif op in ("neq", "not_equals"):
            ok = observed != expected
        elif op in ("in", "one_of"):
            ok = observed in {str(v).strip().casefold() for v in criterion.value}
        elif op in ("contains",):
            ok = expected in observed
        elif op in ("gte", "lte", "gt", "lt"):
            a, b = float(observed), float(criterion.value)
            ok = {"gte": a >= b, "lte": a <= b, "gt": a > b, "lt": a < b}[op]
        elif op == "present":
            ok = usable[-1].get("status") == "present"
        elif op == "negative":
            ok = usable[-1].get("status") == "negative"
        else:
            return CriterionResult(
                asdict(criterion), "unknown", usable, f"unsupported criterion operator: {op}"
            )
    except (TypeError, ValueError):
        return CriterionResult(
            asdict(criterion), "unknown", usable, "criterion value could not be compared safely"
        )
    # For exclusionary criteria, a match means the option is ineligible.
    satisfied = not ok if criterion.polarity == "exclusionary" else ok
    return CriterionResult(
        asdict(criterion),
        "met" if satisfied else "unmet",
        usable,
        "criterion satisfied" if satisfied else "criterion not satisfied",
    )


def evaluate_option(option: dict, patient_state: dict) -> dict:
    """Evaluate a metadata-structured option. Incomplete metadata produces unknowns/abstention."""
    source_type = option.get("source_type", "unknown")
    if source_type == "observed_treatment":
        return {
            "id": option.get("id"),
            "status": "ineligible",
            "reason": "received treatment is not a recommendation",
            "criteria": [],
            "regimen": None,
            "rank_score": None,
        }
    if source_type not in {"guideline", "clinical_study"}:
        return {
            "id": option.get("id"),
            "status": "ineligible",
            "reason": "source is not a guideline or clinical study",
            "criteria": [],
            "regimen": None,
            "rank_score": None,
        }
    criteria = []
    for raw in option.get("required_criteria", []):
        criteria.append(Criterion(**(raw | {"polarity": "required"})))
    for raw in option.get("exclusionary_criteria", []):
        criteria.append(Criterion(**(raw | {"polarity": "exclusionary"})))
    source_text = str(option.get("text", ""))
    source_id = str(option.get("source_id") or option.get("id", ""))
    evaluated = []
    for criterion in criteria:
        if (
            criterion.source_id != source_id
            or not criterion.exact_passage
            or criterion.exact_passage not in source_text
        ):
            evaluated.append(
                CriterionResult(
                    asdict(criterion),
                    "unknown",
                    [],
                    "eligibility criterion lacks an exact passage from this source",
                )
            )
        else:
            evaluated.append(evaluate_criterion(criterion, patient_state))
    known_exclusion = any(
        x.criterion["polarity"] == "exclusionary" and x.status == "unmet" for x in evaluated
    )
    known_failure = any(x.criterion["polarity"] == "required" and x.status == "unmet" for x in evaluated)
    unresolved = any(x.status == "unknown" for x in evaluated)
    contradictions = [f for f in patient_state.get("facts", []) if f.get("conflict")]
    stale_required = [
        x for x in evaluated if x.status == "unknown" and x.reason == "patient finding is stale"
    ]
    status = (
        "ineligible"
        if known_exclusion or known_failure
        else "unknown"
        if unresolved or contradictions
        else "eligible"
    )
    reason = (
        "exclusion criterion met"
        if known_exclusion
        else "required criterion unmet"
        if known_failure
        else "eligibility cannot be established from current, non-contradictory findings"
        if status == "unknown"
        else "all structured criteria met"
    )
    regimen = option.get("regimen")
    if regimen:
        regimen = asdict(RegimenDetails(**regimen))
        if (
            regimen.get("source_id") != source_id
            or not regimen.get("exact_passage")
            or regimen["exact_passage"] not in source_text
        ):
            regimen = None
    else:
        regimen = None
    if not criteria:
        status, reason = "unknown", "source provides no structured eligibility criteria"
    return {
        "id": option.get("id"),
        "status": status,
        "reason": reason,
        "criteria": [asdict(x) for x in evaluated],
        "regimen": regimen,
        "rank_score": _rank_score(option) if status == "eligible" else None,
        "stale_required_findings": len(stale_required),
    }


def _rank_score(option: dict) -> float:
    """Transparent ordinal ranking signal; explicitly not a probability or clinical confidence."""
    strength = {"high": 3, "moderate": 2, "low": 1}.get(str(option.get("evidence_quality", "")).casefold(), 0)
    guideline = 2 if option.get("source_type") == "guideline" else 1
    match = {"exact": 3, "matched_entity_stage": 2, "matched_entity": 1}.get(
        option.get("population_match"), 0
    )
    recency = 0
    try:
        year = int(str(option.get("publication_date", ""))[:4])
        recency = max(0, 3 - (date.today().year - year) // 3)
    except (TypeError, ValueError):
        pass
    return float(strength * 3 + guideline * 2 + match * 2 + recency)


def evaluate_and_rank(options: list[dict], patient_state: dict, *, calibration: dict | None = None) -> dict:
    results = [evaluate_option(option, patient_state) for option in options]
    eligible = sorted(
        (x for x in results if x["status"] == "eligible"), key=lambda x: (-x["rank_score"], str(x["id"]))
    )
    calibrated = bool(
        calibration
        and calibration.get("status") == "tumor_board_held_out"
        and calibration.get("n_reviewed", 0) >= calibration.get("minimum_n", 30)
        and calibration.get("artifact_id")
    )
    return {
        "options": results,
        "eligible_ranking": eligible,
        "abstain": not bool(eligible),
        "calibration": {
            "status": "available" if calibrated else "unavailable",
            "source": "held-out tumor-board-reviewed cases" if calibrated else None,
            "confidence": None,
            "artifact_id": calibration.get("artifact_id") if calibrated else None,
            "conformal_prediction_establishes_correctness": False,
        },
        "clinical_release": False,
        "limitations": [
            "Ranking score is ordinal, not probability of benefit.",
            "No dose is inferred; dose detail requires an exact cited regimen passage.",
            "Unmet or unknown required criteria exclude an option from the eligible ranking.",
        ],
    }
