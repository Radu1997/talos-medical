"""Extract ICU observations from the supplied clinical records."""
import math
import re
from datetime import date, datetime

LOINC_SYSTEM = "http://loinc.org"
UCUM_SYSTEM = "http://unitsofmeasure.org"

SUPPORTED_CODES = {
    "8867-4": "heart_rate",
    "9279-1": "respiratory_rate",
    "2708-6": "oxygen_saturation",
    "59408-5": "oxygen_saturation",
    "8480-6": "systolic_bp",
    "8462-4": "diastolic_bp",
    "8310-5": "temperature",
}

FINAL_STATUSES = {"final", "amended", "corrected"}

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_decision_date(decision_date):
    if not isinstance(decision_date, str) or not _DATE_RE.match(decision_date):
        raise ValueError("decision_date must be an ISO YYYY-MM-DD string")
    try:
        return date.fromisoformat(decision_date)
    except ValueError:
        raise ValueError("decision_date must be a valid ISO YYYY-MM-DD date")


def _parse_iso_date(value):
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if _DATE_RE.match(text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            return None
    candidate = text
    if candidate.endswith("Z") or candidate.endswith("z"):
        candidate = candidate[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        return None
    return parsed.date()


def _is_entered_in_error(resource):
    if not isinstance(resource, dict):
        return False
    status = resource.get("status")
    return isinstance(status, str) and status == "entered-in-error"


def _iter_bundle_entries(bundle):
    result = []
    if not isinstance(bundle, dict):
        return result
    entries = bundle.get("entry")
    if not isinstance(entries, list):
        return result
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        resource = entry.get("resource")
        if not isinstance(resource, dict):
            continue
        result.append((idx, entry, resource))
    return result


def _find_loinc_code(codings):
    if not isinstance(codings, list):
        return None
    for coding in codings:
        if not isinstance(coding, dict):
            continue
        system = coding.get("system")
        code = coding.get("code")
        if system == LOINC_SYSTEM and isinstance(code, str) and code in SUPPORTED_CODES:
            return code
    return None


def _extract_effective_date(resource):
    if not isinstance(resource, dict):
        return None, True
    if "effectiveDateTime" in resource:
        parsed = _parse_iso_date(resource.get("effectiveDateTime"))
        return parsed, parsed is None
    period = resource.get("effectivePeriod")
    if isinstance(period, dict) and "start" in period:
        parsed = _parse_iso_date(period.get("start"))
        return parsed, parsed is None
    return None, True


def _has_timestamp(resource):
    if not isinstance(resource, dict):
        return False
    if "effectiveDateTime" in resource:
        return True
    period = resource.get("effectivePeriod")
    if isinstance(period, dict) and "start" in period:
        return True
    return False


def _has_data_absent(resource):
    if not isinstance(resource, dict):
        return False
    dar = resource.get("dataAbsentReason")
    if isinstance(dar, dict):
        return True
    return False


def _extract_numeric(value_quantity, issues):
    if not isinstance(value_quantity, dict):
        issues.append("missing_numeric_value")
        return None
    raw = value_quantity.get("value")
    if raw is None or isinstance(raw, bool):
        issues.append("missing_numeric_value")
        return None
    if isinstance(raw, (int, float)):
        num = float(raw)
        if not math.isfinite(num):
            issues.append("missing_numeric_value")
            return None
        return raw
    issues.append("missing_numeric_value")
    return None


def _extract_unit(value_quantity, issues):
    if not isinstance(value_quantity, dict):
        issues.append("missing_ucum_unit")
        return None
    unit = value_quantity.get("unit")
    system = value_quantity.get("system")
    code = value_quantity.get("code")
    if system != UCUM_SYSTEM or not isinstance(code, str) or not code:
        issues.append("missing_ucum_unit")
    if isinstance(unit, str) and unit:
        return unit
    if isinstance(code, str) and code:
        return code
    return None


def _status_is_final(resource):
    if not isinstance(resource, dict):
        return False
    status = resource.get("status")
    if not isinstance(status, str):
        return False
    return status in FINAL_STATUSES


def _build_record(resource, bundle_path, field, code, issues):
    effective, invalid = _extract_effective_date(resource)
    if invalid:
        issues.append("missing_or_invalid_date")

    value = None
    unit = None
    if _has_data_absent(resource):
        issues.append("data_absent")
    else:
        vq = resource.get("valueQuantity") if isinstance(resource, dict) else None
        value = _extract_numeric(vq, issues)
        unit = _extract_unit(vq, issues)

    if not _status_is_final(resource):
        issues.append("not_final")

    return {
        "bundle_path": bundle_path,
        "field": field,
        "code": code,
        "value": value,
        "unit": unit,
        "effective_date": effective.isoformat() if effective else None,
        "issues": issues,
    }


def _process_component(component, bundle_path, parent_effective, parent_invalid, parent_future, parent_status_issue, parent_data_absent, decision):
    issues = []
    code_obj = component.get("code")
    codings = code_obj.get("coding") if isinstance(code_obj, dict) else None
    code = _find_loinc_code(codings)
    if code is None:
        return None, False
    field = SUPPORTED_CODES[code]

    if _has_timestamp(component):
        comp_effective, comp_invalid = _extract_effective_date(component)
        effective = comp_effective
        invalid = comp_invalid
        future = comp_effective is not None and comp_effective > decision
    else:
        effective = parent_effective
        invalid = parent_invalid
        future = parent_future

    if future:
        return None, True

    if invalid:
        issues.append("missing_or_invalid_date")
    if parent_status_issue:
        issues.append("not_final")

    value = None
    unit = None
    if parent_data_absent or _has_data_absent(component):
        issues.append("data_absent")
    else:
        vq = component.get("valueQuantity")
        value = _extract_numeric(vq, issues)
        unit = _extract_unit(vq, issues)

    return {
        "bundle_path": bundle_path,
        "field": field,
        "code": code,
        "value": value,
        "unit": unit,
        "effective_date": effective.isoformat() if effective else None,
        "issues": issues,
    }, False


def extract_icu_observations(bundle, decision_date):
    decision = _parse_decision_date(decision_date)
    records = []
    excluded_future = 0

    for idx, entry, resource in _iter_bundle_entries(bundle):
        if resource.get("resourceType") != "Observation":
            continue
        if _is_entered_in_error(resource):
            continue

        bundle_path = "entry[%d].resource" % idx

        code_obj = resource.get("code")
        codings = code_obj.get("coding") if isinstance(code_obj, dict) else None
        top_code = _find_loinc_code(codings)

        effective, invalid = _extract_effective_date(resource)
        parent_future = effective is not None and effective > decision

        status_issue = not _status_is_final(resource)
        data_absent = _has_data_absent(resource)

        if top_code is not None:
            if parent_future:
                excluded_future += 1
            else:
                issues = []
                if invalid:
                    issues.append("missing_or_invalid_date")
                value = None
                unit = None
                if data_absent:
                    issues.append("data_absent")
                else:
                    vq = resource.get("valueQuantity")
                    value = _extract_numeric(vq, issues)
                    unit = _extract_unit(vq, issues)
                if status_issue:
                    issues.append("not_final")
                records.append({
                    "bundle_path": bundle_path,
                    "field": SUPPORTED_CODES[top_code],
                    "code": top_code,
                    "value": value,
                    "unit": unit,
                    "effective_date": effective.isoformat() if effective else None,
                    "issues": issues,
                })

        components = resource.get("component")
        if isinstance(components, list):
            for c_idx, component in enumerate(components):
                if not isinstance(component, dict):
                    continue
                comp_path = "%s.component[%d]" % (bundle_path, c_idx)
                rec, comp_future = _process_component(
                    component,
                    comp_path,
                    effective,
                    invalid,
                    parent_future,
                    status_issue,
                    data_absent,
                    decision,
                )
                if comp_future:
                    excluded_future += 1
                elif rec is not None:
                    records.append(rec)

    return {"records": records, "excluded_future": excluded_future}
