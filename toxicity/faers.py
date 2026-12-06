"""Crawl FDA FAERS via openFDA and keep oncology-indication case reports."""
from __future__ import annotations

from dataclasses import dataclass, field

CANCER_TERMS = (
    "neoplasm", "cancer", "carcinoma", "lymphoma", "leukemia", "leukaemia",
    "myeloma", "sarcoma", "tumour", "tumor", "melanoma", "adenocarcinoma",
    "metastatic", "malignan",
)
AGE_UNITS = {"801": 1.0, "802": 1.0 / 12.0, "803": 1.0 / 52.0, "804": 1.0 / 365.0, "805": 1.0 / 8760.0}


@dataclass
class ToxicityReport:
    report_id: str
    received_date: str
    serious: bool
    age_years: float | None
    sex: str
    drug: str
    indication: str
    reactions: list = field(default_factory=list)


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _cancer_indication(text):
    lowered = text.casefold()
    return any(term in lowered for term in CANCER_TERMS)


def _age(patient):
    raw = patient.get("patientonsetage")
    unit = str(patient.get("patientonsetageunit") or "")
    try:
        years = float(raw) * AGE_UNITS.get(unit, 1.0)
    except (TypeError, ValueError):
        return None
    return round(years, 1) if 0 <= years <= 120 else None


def _sex(patient):
    return {"1": "male", "2": "female"}.get(str(patient.get("patientsex")), "unknown")


def parse_report(payload):
    """Return a ToxicityReport or None when the report is not oncology-indicated."""
    if not isinstance(payload, dict):
        raise ValueError("report must be a dict")
    patient = payload.get("patient") or {}
    reactions = [{"term": _text(item.get("reactionmeddrapt")),
                  "outcome": _text(item.get("reactionoutcome"))}
                 for item in patient.get("reaction") or [] if _text(item.get("reactionmeddrapt"))]
    if not reactions:
        return None
    primary = None
    for drug in patient.get("drug") or []:
        indication = _text(drug.get("drugindication"))
        if _cancer_indication(indication):
            primary = (drug, indication)
            break
    if primary is None:
        return None
    drug, indication = primary
    return ToxicityReport(
        report_id=_text(payload.get("safetyreportid")),
        received_date=_text(payload.get("receivedate")),
        serious=str(payload.get("serious")) == "1",
        age_years=_age(patient),
        sex=_sex(patient),
        drug=_text(drug.get("medicinalproduct")),
        indication=indication,
        reactions=reactions,
    )


def fetch_reports(drug, limit=20, timeout=60):
    """Crawl openFDA FAERS for one medicinal product, keeping oncology reports."""
    import requests

    if not isinstance(drug, str) or not drug.strip():
        raise ValueError("drug must be a non-empty string")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100")
    response = requests.get(
        "https://api.fda.gov/drug/event.json",
        params={"search": 'patient.drug.medicinalproduct:"%s"' % drug, "limit": limit},
        timeout=timeout,
    )
    response.raise_for_status()
    reports = []
    for payload in response.json().get("results", []):
        parsed = parse_report(payload)
        if parsed is not None:
            reports.append(parsed)
    return reports
