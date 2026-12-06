"""Aggregate open longitudinal corpora without retaining source-person identifiers."""

from collections import Counter, defaultdict
from datetime import datetime
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import statistics


SOURCE = {
    "name": "MIMIC-IV Clinical Database Demo",
    "version": "2.2",
    "url": "https://physionet.org/content/mimic-iv-demo/2.2/",
    "license": "Open Data Commons Open Database License v1.0",
    "doi": "10.13026/dp1f-ex47",
    "scope": "Open deidentified ICU/hospital demo; descriptive physiology only, not oncology-specific or causal.",
}

LABS = {
    "50861": ("alt", "1742-6", "U/L", 1.0, 10000.0),
    "50862": ("albumin", "1751-7", "g/dL", 0.5, 7.0),
    "50878": ("ast", "1920-8", "U/L", 1.0, 10000.0),
    "50885": ("bilirubin_total", "1975-2", "mg/dL", 0.1, 50.0),
    "50889": ("crp", "1988-5", "mg/L", 0.1, 500.0),
    "50912": ("creatinine", "2160-0", "mg/dL", 0.1, 30.0),
    "51222": ("hemoglobin", "718-7", "g/dL", 2.0, 25.0),
    "51265": ("platelets", "777-3", "10*3/uL", 1.0, 2000.0),
    "51301": ("wbc", "6690-2", "10*3/uL", 0.1, 200.0),
}

VITALS = {
    "220045": ("heart_rate", "8867-4", "/min", 20.0, 250.0),
    "220179": ("systolic_bp", "8480-6", "mm[Hg]", 40.0, 300.0),
    "220180": ("diastolic_bp", "8462-4", "mm[Hg]", 20.0, 200.0),
    "220277": ("spo2", "59408-5", "%", 20.0, 100.0),
    "223762": ("temperature", "8310-5", "Cel", 25.0, 45.0),
}

UNIT_NORMALIZATION = {
    "%": "%",
    "#/hpf": "/[HPF]",
    "#/lpf": "/[LPF]",
    "#/uL": "/uL",
    "bpm": "/min",
    "cm": "cm",
    "cmH2O": "cm[H2O]",
    "fL": "fL",
    "g/dL": "g/dL",
    "g/dl": "g/dL",
    "Inch": "[in_i]",
    "insp/min": "/min",
    "IU/L": "[IU]/L",
    "K/uL": "10*3/uL",
    "kg": "kg",
    "L/min": "L/min",
    "L/min/m2": "L/min/m2",
    "m/uL": "10*6/uL",
    "mA": "mA",
    "mEq/L": "meq/L",
    "mg/dL": "mg/dL",
    "mg/g": "mg/g",
    "mg/L": "mg/L",
    "min": "min",
    "mL": "mL",
    "ml/hr": "mL/h",
    "ml/kg": "mL/kg",
    "ml/min": "mL/min",
    "mL/m2": "mL/m2",
    "mm Hg": "mm[Hg]",
    "mmHg": "mm[Hg]",
    "mmol/L": "mmol/L",
    "mOsm/kg": "mosm/kg",
    "mV": "mV",
    "ng/dL": "ng/dL",
    "ng/mL": "ng/mL",
    "pg": "pg",
    "pg/mL": "pg/mL",
    "Ratio": "1",
    "sec": "s",
    "ug/dL": "ug/dL",
    "ug/mL": "ug/mL",
    "uIU/mL": "u[IU]/mL",
    "°C": "Cel",
    "°F": "[degF]",
}


def _sha256(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _time(value):
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _quantile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = fraction * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _rounded(value):
    return None if value is None else round(value, 6)


def _series_summary(values, deltas, units, subjects, excluded):
    return {
        "observations": len(values),
        "source_subjects": len(subjects),
        "excluded_out_of_bounds": excluded,
        "units_seen": dict(sorted(units.items())),
        "distribution": {
            "min": _rounded(min(values) if values else None),
            "q05": _rounded(_quantile(values, 0.05)),
            "q25": _rounded(_quantile(values, 0.25)),
            "median": _rounded(_quantile(values, 0.5)),
            "q75": _rounded(_quantile(values, 0.75)),
            "q95": _rounded(_quantile(values, 0.95)),
            "max": _rounded(max(values) if values else None),
            "mean": _rounded(statistics.fmean(values) if values else None),
            "sd": _rounded(statistics.stdev(values) if len(values) > 1 else 0.0 if values else None),
        },
        "positive_interval_hours": {
            "count": len(deltas),
            "median": _rounded(_quantile(deltas, 0.5)),
            "q25": _rounded(_quantile(deltas, 0.25)),
            "q75": _rounded(_quantile(deltas, 0.75)),
        },
    }


def _correlation(left, right):
    if len(left) < 3 or len(left) != len(right):
        return None
    left_mean = statistics.fmean(left)
    right_mean = statistics.fmean(right)
    numerator = sum((a - left_mean) * (b - right_mean) for a, b in zip(left, right))
    left_ss = sum((a - left_mean) ** 2 for a in left)
    right_ss = sum((b - right_mean) ** 2 for b in right)
    if left_ss <= 0 or right_ss <= 0:
        return None
    return numerator / math.sqrt(left_ss * right_ss)


def _dimension(path):
    result = {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            itemid = row.get("itemid")
            if not itemid:
                continue
            result[itemid] = {
                "label": row.get("label") or "",
                "category": row.get("category") or "",
                "fluid": row.get("fluid") or "",
                "dictionary_unit": row.get("unitname") or "",
            }
    return result


def _catalog_entry(table, itemid, metadata, item_values, item_units, item_subjects, total_subjects, min_support):
    ordered = sorted(item_values)
    unit_count = sum(item_units.values())
    dominant_unit, dominant_count = (item_units.most_common(1)[0] if item_units else ("unknown", 0))
    stability = dominant_count / unit_count if unit_count else 0.0
    reasons = []
    if not metadata.get("label"):
        reasons.append("missing_dictionary_label")
    if len(ordered) < min_support:
        reasons.append("insufficient_numeric_support")
    if dominant_unit == "unknown":
        reasons.append("unit_missing")
    elif stability < 0.8:
        reasons.append("unit_not_stable")
    if dominant_unit not in UNIT_NORMALIZATION:
        reasons.append("unit_not_normalized")
    if len(ordered) > 1 and min(ordered) == max(ordered):
        reasons.append("no_numeric_variation")
    robust_lower = _quantile(ordered, 0.01)
    robust_upper = _quantile(ordered, 0.99)
    if robust_lower is None or robust_upper is None or robust_lower >= robust_upper:
        if "no_numeric_variation" not in reasons:
            reasons.append("robust_bounds_unavailable")
    return {
        "source_table": table,
        "source_system": "https://mimic.mit.edu/fhir/CodeSystem/mimic-itemid",
        "source_code": itemid,
        "label": metadata.get("label") or None,
        "category": metadata.get("category") or None,
        "fluid": metadata.get("fluid") or None,
        "observations": len(ordered),
        "source_subjects": len(item_subjects),
        "source_subject_missing_fraction": _rounded(1.0 - (len(item_subjects) / total_subjects)) if total_subjects else None,
        "units_seen": dict(sorted(item_units.items())),
        "dominant_unit": dominant_unit,
        "normalized_unit": UNIT_NORMALIZATION.get(dominant_unit),
        "dominant_unit_fraction": _rounded(stability),
        "robust_distribution": {
            "q01": _rounded(robust_lower),
            "q05": _rounded(_quantile(ordered, 0.05)),
            "q25": _rounded(_quantile(ordered, 0.25)),
            "median": _rounded(_quantile(ordered, 0.5)),
            "q75": _rounded(_quantile(ordered, 0.75)),
            "q95": _rounded(_quantile(ordered, 0.95)),
            "q99": _rounded(robust_upper),
        },
        "supported": not reasons,
        "unsupported_reasons": reasons,
    }


def summarize_mimic_demo(root, *, retrieved_at, expected_hashes=None, min_support=20):
    """Return an aggregate-only summary; source identifiers are temporary join keys."""
    root = Path(root)
    if not isinstance(retrieved_at, str) or not retrieved_at.strip():
        raise ValueError("retrieved_at is required")
    files = {
        "labevents.csv.gz": root / "labevents.csv.gz",
        "chartevents.csv.gz": root / "chartevents.csv.gz",
        "d_labitems.csv.gz": root / "d_labitems.csv.gz",
        "d_items.csv.gz": root / "d_items.csv.gz",
    }
    hashes = {}
    for name, path in files.items():
        if not path.is_file():
            raise ValueError("missing source file: " + name)
        hashes[name] = _sha256(path)
    if expected_hashes is not None:
        if not isinstance(expected_hashes, dict) or hashes != expected_hashes:
            raise ValueError("source checksum mismatch")

    if isinstance(min_support, bool) or not isinstance(min_support, int) or min_support < 2:
        raise ValueError("min_support must be an integer >= 2")
    lab_dimension = _dimension(files["d_labitems.csv.gz"])
    chart_dimension = _dimension(files["d_items.csv.gz"])
    values = defaultdict(list)
    units = defaultdict(Counter)
    subjects = defaultdict(set)
    timestamps = defaultdict(lambda: defaultdict(list))
    daily = defaultdict(lambda: defaultdict(list))
    excluded = Counter()
    item_values = defaultdict(list)
    item_units = defaultdict(Counter)
    item_subjects = defaultdict(set)
    table_subjects = defaultdict(set)

    def consume(path, table, mapping):
        with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                itemid = row.get("itemid")
                number = _number(row.get("valuenum"))
                moment = _time(row.get("charttime"))
                subject = row.get("subject_id")
                if number is not None and moment is not None and subject:
                    item_key = (table, itemid)
                    item_values[item_key].append(number)
                    item_units[item_key][row.get("valueuom") or "unknown"] += 1
                    item_subjects[item_key].add(subject)
                    table_subjects[table].add(subject)
                spec = mapping.get(row.get("itemid"))
                if spec is None:
                    continue
                name, _loinc, _ucum, minimum, maximum = spec
                if number is None or moment is None or not subject:
                    continue
                if number < minimum or number > maximum:
                    excluded[name] += 1
                    continue
                values[name].append(number)
                units[name][row.get("valueuom") or "unknown"] += 1
                subjects[name].add(subject)
                timestamps[name][subject].append(moment)
                daily[(subject, moment.date())][name].append(number)

    consume(files["labevents.csv.gz"], "labevents", LABS)
    consume(files["chartevents.csv.gz"], "chartevents", VITALS)

    concepts = {}
    specifications = {**{v[0]: v for v in LABS.values()}, **{v[0]: v for v in VITALS.values()}}
    for name in sorted(specifications):
        spec = specifications[name]
        deltas = []
        for moments in timestamps[name].values():
            ordered = sorted(set(moments))
            deltas.extend((b - a).total_seconds() / 3600.0 for a, b in zip(ordered, ordered[1:]) if b > a)
        concepts[name] = {
            "loinc": spec[1],
            "ucum": spec[2],
            "descriptive_bounds": [spec[3], spec[4]],
            **_series_summary(values[name], deltas, units[name], subjects[name], excluded[name]),
        }

    paired = {}
    concept_names = sorted(specifications)
    daily_medians = {key: {name: statistics.median(items) for name, items in by_name.items()} for key, by_name in daily.items()}
    for index, left_name in enumerate(concept_names):
        for right_name in concept_names[index + 1:]:
            left_values = []
            right_values = []
            for row in daily_medians.values():
                if left_name in row and right_name in row:
                    left_values.append(row[left_name])
                    right_values.append(row[right_name])
            coefficient = _correlation(left_values, right_values)
            if coefficient is not None:
                paired[left_name + "__" + right_name] = {
                    "paired_subject_days": len(left_values),
                    "pearson": _rounded(coefficient),
                }

    normalized_by_item = {}
    for itemid, spec in LABS.items():
        normalized_by_item[("labevents", itemid)] = {"concept": spec[0], "loinc": spec[1], "ucum": spec[2]}
    for itemid, spec in VITALS.items():
        normalized_by_item[("chartevents", itemid)] = {"concept": spec[0], "loinc": spec[1], "ucum": spec[2]}
    observation_catalog = []
    supported = 0
    for key in sorted(item_values):
        table, itemid = key
        dimension = lab_dimension if table == "labevents" else chart_dimension
        entry = _catalog_entry(table, itemid, dimension.get(itemid, {}), item_values[key], item_units[key], item_subjects[key], len(table_subjects[table]), min_support)
        normalized = normalized_by_item.get(key)
        entry["normalized"] = normalized
        if entry["supported"]:
            supported += 1
        observation_catalog.append(entry)

    return {
        "schema": "onkorag-public-longitudinal-summary-v1",
        "source": {**SOURCE, "retrieved_at": retrieved_at, "files_sha256": hashes},
        "concepts": concepts,
        "observation_catalog": {
            "minimum_numeric_support": min_support,
            "items": observation_catalog,
            "supported_items": supported,
            "unsupported_items": len(observation_catalog) - supported,
            "standardized_items": sum(item["normalized"] is not None for item in observation_catalog),
            "interpretation": "Supported means stable source identifier, label, unit, numeric variation and robust empirical bounds; it does not imply causal or population-representative behavior. LOINC/UCUM mappings are present only when explicitly curated.",
        },
        "same_subject_day_correlations": paired,
        "privacy": {
            "aggregate_only": True,
            "source_identifiers_retained": False,
            "minimum_correlation_pairs": 3,
        },
        "use_constraints": [
            "Descriptive ICU/hospital priors only; not causal drug effects.",
            "Do not treat demo frequencies as population-representative.",
            "Do not copy source patient trajectories into generated patients.",
        ],
    }


def write_summary(summary, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")

