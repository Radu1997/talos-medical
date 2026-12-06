"""Report object and a FHIR CarePlan *draft* (status=draft, intent=proposal) for the tumour board UI."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

DISCLAIMER = ("Research prototype output. Not a medical device. Draft for tumour-board discussion only; "
              "a qualified physician makes and documents every treatment decision (GDPR Art. 22).")


@dataclass
class KeptClaim:
    therapy: str
    text: str
    citations: list[str]
    support: float
    evidence: list[dict] = field(default_factory=list)


@dataclass
class Report:
    pseudonym: str
    entity: str
    status: str                      # "suggest" | "defer"
    defer_reason: str | None
    alpha_treatment: float
    prediction_set: list[str]
    probabilities: dict[str, float]
    group_conditional: bool          # True if Mondrian quantile for this entity was used
    alpha_claims: float
    claim_threshold: float
    claims: list[KeptClaim] = field(default_factory=list)
    claims_dropped: int = 0
    research_hypotheses: list[str] = field(default_factory=list)
    model_version: str = "0.1.0"
    disclaimer: str = DISCLAIMER

    def to_dict(self) -> dict:
        return asdict(self)


def to_fhir_careplan_draft(r: Report, therapy_system: str = "urn:onkorag:obds-therapieart") -> dict:
    activities = [{"detail": {"status": "not-started",
                              "code": {"coding": [{"system": therapy_system, "code": code}
                                                  for code in label.split("+")],
                                       "text": label}}}
                  for label in r.prediction_set] if r.status == "suggest" else []
    notes = [{"text": DISCLAIMER},
             {"text": f"Conformal set at alpha={r.alpha_treatment} "
                      f"({'entity-conditional' if r.group_conditional else 'marginal'} guarantee). "
                      f"Status: {r.status}{' - ' + r.defer_reason if r.defer_reason else ''}."}]
    notes += [{"text": f"[{c.therapy}] {c.text} (sources: {', '.join(c.citations)})"} for c in r.claims]
    notes += [{"text": f"RESEARCH ONLY: {h}"} for h in r.research_hypotheses]
    return {"resourceType": "CarePlan", "status": "draft", "intent": "proposal",
            "subject": {"identifier": {"system": "urn:onkorag:pseudonym", "value": r.pseudonym}},
            "activity": activities, "note": notes}
