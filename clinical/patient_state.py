"""Identity-minimised patient-state extraction from FHIR R4 bundles.

Values retain resource provenance and time. Missing, explicit negative, stale, and
contradictory findings remain distinct; this module does not resolve conflicts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
import hashlib
import re

from onkorag.fhir.profiles import LOINC, role_of


@dataclass(frozen=True)
class PatientFact:
    field: str
    value: str | int | float | bool | None
    status: str  # present | negative | absent
    resource_type: str | None = None
    resource_id: str | None = None
    code: str | None = None
    effective_date: str | None = None
    recorded_date: str | None = None
    unit: str | None = None
    stale: bool = False
    conflict: bool = False
    provenance: str = "FHIR"


@dataclass
class PatientState:
    decision_date: str
    facts: list[PatientFact] = field(default_factory=list)
    flags: list[dict] = field(default_factory=list)

    def values(self, field_name: str) -> list[PatientFact]:
        return [fact for fact in self.facts if fact.field == field_name]

    def to_dict(self) -> dict:
        return {
            "decision_date": self.decision_date,
            "facts": [asdict(fact) for fact in self.facts],
            "flags": self.flags,
        }


ALIASES = {
    "histology": ("histology", "morphology", "icdo3-morphology"),
    "tnm_t": ("pt", "ct", "pathological t", "clinical t", "tumor category"),
    "tnm_n": ("pn", "cn", "pathological n", "clinical n", "node category"),
    "tnm_m": ("pm", "cm", "pathological m", "clinical m", "metastasis category"),
    "stage": ("stage", "uicc", "ajcc"),
    "performance_status": ("ecog", "performance status", "karnofsky"),
    "patient_preference": ("preference", "patient goal", "patient preference"),
    "organ_function": (
        "creatinine",
        "egfr",
        "bilirubin",
        "ast",
        "alt",
        "neutrophil",
        "platelet",
        "hemoglobin",
    ),
    "comorbidity": ("comorbid", "heart failure", "renal disease", "neuropathy"),
    "treatment_history": ("therapy", "treatment", "medication", "procedure"),
    "biomarker": (
        "biomarker",
        "her2",
        "er",
        "pr",
        "pdl1",
        "msi",
        "mss",
        "brca",
        "kras",
        "braf",
        "egfr",
        "alk",
        "ros1",
        "ntrk",
        "tmb",
    ),
}
STALE_DAYS = {
    "biomarker": 365 * 2,
    "tnm_t": 365,
    "tnm_n": 365,
    "tnm_m": 365,
    "stage": 365,
    "performance_status": 90,
    "organ_function": 30,
}


def _text(concept: dict | None) -> str | None:
    if not isinstance(concept, dict):
        return None
    for coding in concept.get("coding", []):
        if coding.get("display"):
            return str(coding["display"])
    if concept.get("text"):
        return str(concept["text"])
    for coding in concept.get("coding", []):
        if coding.get("code"):
            return str(coding["code"])
    return None


def _date(res: dict) -> str | None:
    for key in (
        "effectiveDateTime",
        "issued",
        "performedDateTime",
        "onsetDateTime",
        "recordedDate",
        "authoredOn",
        "date",
    ):
        raw = res.get(key)
        if raw:
            try:
                return date.fromisoformat(str(raw)[:10]).isoformat()
            except ValueError:
                continue
    for key in ("effectivePeriod", "performedPeriod"):
        raw = res.get(key, {}).get("start")
        if raw:
            try:
                return date.fromisoformat(str(raw)[:10]).isoformat()
            except ValueError:
                pass
    return None


def _value(res: dict):
    for key in (
        "valueCodeableConcept",
        "valueString",
        "valueBoolean",
        "valueInteger",
        "valueDecimal",
        "valueQuantity",
        "valueRange",
    ):
        if key not in res:
            continue
        value = res[key]
        if key == "valueCodeableConcept":
            return _text(value), None
        if key == "valueQuantity" and isinstance(value, dict):
            return value.get("value"), value.get("code") or value.get("unit")
        if key == "valueRange" and isinstance(value, dict):
            lo, hi = value.get("low", {}), value.get("high", {})
            return f"{lo.get('value')}–{hi.get('value')}", lo.get("code") or hi.get("code")
        return value, None
    return None, None


def _category(resource_type: str, label: str, code: str) -> str:
    s = f"{label} {code}".casefold()
    for field_name, terms in ALIASES.items():
        if any(term in s for term in terms):
            return field_name
    if resource_type in ("MedicationStatement", "MedicationAdministration", "MedicationRequest", "Procedure"):
        return "treatment_history"
    if resource_type == "Condition":
        return "comorbidity"
    return "other"


def build_patient_state(
    bundle: dict, *, decision_date: str | date | None = None, stale_days: dict[str, int] | None = None
) -> PatientState:
    """Extract state without identifiers; contradictions are flagged, never silently selected."""
    if decision_date is None:
        dates = []
        for entry in bundle.get("entry", []):
            res = entry.get("resource", {})
            if res.get("resourceType") == "CarePlan" and res.get("created"):
                dates.append(str(res["created"])[:10])
        decision = max(dates) if dates else date.today().isoformat()
    else:
        decision = decision_date.isoformat() if isinstance(decision_date, date) else str(decision_date)[:10]
    try:
        decision_day = date.fromisoformat(decision)
    except ValueError as exc:
        raise ValueError("decision_date must be an ISO date") from exc
    limits = STALE_DAYS | (stale_days or {})
    state = PatientState(decision)
    pending: list[PatientFact] = []

    def safe_id(value):
        return hashlib.sha256(str(value).encode()).hexdigest()[:12] if value else None

    for entry in bundle.get("entry", []):
        res = entry.get("resource", {})
        rtype, rid = res.get("resourceType"), res.get("id")
        role = role_of(res)
        if rtype == "Patient":
            birth = res.get("birthDate")
            if birth:
                try:
                    born = date.fromisoformat(birth[:10])
                    age = (
                        decision_day.year
                        - born.year
                        - ((decision_day.month, decision_day.day) < (born.month, born.day))
                    )
                    pending.append(
                        PatientFact(
                            "age", age, "present", "Patient", safe_id(rid), "birthDate", decision, None
                        )
                    )
                    if not 0 <= age <= 100:
                        state.flags.append(
                            {
                                "kind": "data_quality",
                                "field": "age",
                                "resource_id": safe_id(rid),
                                "reason": "age outside supported range 0..100",
                                "value": age,
                            }
                        )
                except ValueError:
                    state.flags.append({"kind": "invalid_date", "resource_id": safe_id(rid), "field": "age"})
            continue
        if rtype == "QuestionnaireResponse":

            def answers(items):
                for item in items or []:
                    label = str(item.get("text") or item.get("linkId") or "")
                    if any(term in label.casefold() for term in ALIASES["patient_preference"]):
                        for answer in item.get("answer", []):
                            value, unit = _value(answer)
                            if value is not None:
                                pending.append(
                                    PatientFact(
                                        "patient_preference",
                                        value,
                                        "present",
                                        rtype,
                                        safe_id(rid),
                                        label,
                                        _date(res),
                                        res.get("authored"),
                                        unit,
                                    )
                                )
                    answers(item.get("item", []))

            answers(res.get("item", []))
            continue
        if rtype in {"Observation", "MedicationRequest"} and res.get("status") == "entered-in-error":
            continue
        code = (
            _text(res.get("code"))
            or (_text(res.get("medicationCodeableConcept")) if rtype == "MedicationRequest" else "")
            or ""
        )
        label = str(res.get("code", {}).get("text", "")) if isinstance(res.get("code"), dict) else ""
        category = (
            "cancer_type"
            if role == "primary_tumor"
            else "histology"
            if role == "histology"
            else "stage"
            if role == "tnm"
            else "biomarker"
            if role == "biomarker"
            else "treatment_history"
            if role in {"therapy_op", "therapy_st", "therapy_sys"}
            else "comorbidity"
            if role == "patho_finding"
            else _category(rtype or "", label + " " + code, code)
        )
        if role == "tnm":
            axes = {
                LOINC[axis]: field_name
                for axis, field_name in (
                    ("pT", "tnm_t"),
                    ("cT", "tnm_t"),
                    ("pN", "tnm_n"),
                    ("cN", "tnm_n"),
                    ("pM", "tnm_m"),
                    ("cM", "tnm_m"),
                )
            }
            for component in res.get("component", []):
                component_codes = [
                    str(c.get("code", "")) for c in component.get("code", {}).get("coding", [])
                ]
                field_name = next((axes[x] for x in component_codes if x in axes), None)
                value, component_unit = _value(component)
                if field_name and value is not None:
                    pending.append(
                        PatientFact(
                            field_name,
                            value,
                            "present",
                            rtype,
                            safe_id(rid),
                            ",".join(component_codes),
                            _date(res),
                            res.get("recordedDate"),
                            component_unit,
                        )
                    )
            stage, stage_unit = _value(res)
            if stage is not None:
                pending.append(
                    PatientFact(
                        "stage",
                        stage,
                        "present",
                        rtype,
                        safe_id(rid),
                        code or label or None,
                        _date(res),
                        res.get("recordedDate"),
                        stage_unit,
                    )
                )
            continue
        if rtype == "MedicationRequest" and res.get("intent") not in {
            "order",
            "original-order",
            "reflex-order",
            "filler-order",
            "instance-order",
        }:
            state.flags.append(
                {
                    "kind": "medication_request_not_order",
                    "resource_id": safe_id(rid),
                    "reason": "Proposal or plan is not documented medication administration.",
                }
            )
            continue
        if rtype == "Condition" and any(
            str(x.get("code", "")).casefold() in {"refuted", "entered-in-error"}
            for x in res.get("verificationStatus", {}).get("coding", [])
        ):
            pending.append(
                PatientFact(
                    category,
                    code or label or None,
                    "negative",
                    rtype,
                    safe_id(rid),
                    code or label or None,
                    _date(res),
                    res.get("recordedDate"),
                )
            )
            continue
        if category == "other":
            continue
        effective = _date(res)
        raw_value, unit = _value(res)
        if raw_value is None and (rtype == "Condition" or category == "treatment_history"):
            raw_value = code or label or None
        if raw_value is None:
            pending.append(
                PatientFact(
                    category,
                    None,
                    "absent",
                    rtype,
                    safe_id(rid),
                    code or label,
                    effective,
                    res.get("recordedDate"),
                    unit,
                )
            )
            continue
        negative = raw_value is False or str(raw_value).strip().casefold() in {
            "negative",
            "not detected",
            "absent",
            "no",
            "false",
            "not present",
        }
        stale = False
        if effective and category in limits:
            try:
                stale = (decision_day - date.fromisoformat(effective)).days > limits[category]
            except ValueError:
                pass
        elif not effective and category in limits:
            stale = True
        pending.append(
            PatientFact(
                category,
                raw_value,
                "negative" if negative else "present",
                rtype,
                safe_id(rid),
                code or label or None,
                effective,
                res.get("recordedDate"),
                unit,
                stale,
            )
        )
    # Mark all competing active values when they disagree; preserve every source.
    groups: dict[str, list[int]] = {}
    for i, fact in enumerate(pending):
        if fact.status != "absent":
            groups.setdefault((fact.field, fact.code), []).append(i)
    for (field_name, _code), indexes in groups.items():
        values = {str(pending[i].value).strip().casefold() for i in indexes if not pending[i].stale}
        if len(values) > 1:
            for i in indexes:
                pending[i] = PatientFact(**(asdict(pending[i]) | {"conflict": True}))
            state.flags.append(
                {
                    "kind": "contradiction",
                    "field": field_name,
                    "resource_ids": [pending[i].resource_id for i in indexes],
                }
            )
    for fact in pending:
        if fact.stale:
            state.flags.append(
                {
                    "kind": "stale",
                    "field": fact.field,
                    "resource_id": fact.resource_id,
                    "effective_date": fact.effective_date,
                }
            )
    present_fields = {fact.field for fact in pending}
    expected = {
        "age",
        "cancer_type",
        "histology",
        "tnm_t",
        "tnm_n",
        "tnm_m",
        "stage",
        "biomarker",
        "treatment_history",
        "performance_status",
        "organ_function",
        "comorbidity",
        "patient_preference",
    }
    for field_name in sorted(expected - present_fields):
        pending.append(PatientFact(field_name, None, "absent"))
    state.facts = pending
    return state
