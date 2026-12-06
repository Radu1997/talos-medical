"""Validate measured longitudinal episodes for an external tumor-response transfer experiment.

Each release uses one canonical patient namespace and identifies every underlying
study, including studies inherited from a re-export. Source references identify
the original observations. Their release digest is producer-declared provenance.
"""

import json
import math
import re
from pathlib import Path

from onkorag.core.artifacts import file_sha256
from onkorag.core.numbers import finite_number, positive_number


# Tolerate floating-point subtraction of day stamps (less than nine microseconds).
HORIZON_ROUNDOFF_DAYS = 1e-10


def _text(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{key} must be a nonempty identifier without surrounding whitespace")
    return value


def _names(data, key, minimum=1):
    values = data.get(key)
    if (not isinstance(values, list) or len(values) < minimum or
            any(not isinstance(v, str) or not v.strip() or v != v.strip() for v in values)):
        raise ValueError(f"{key} needs at least {minimum} nonempty string identifiers")
    if len({v.casefold() for v in values}) != len(values):
        raise ValueError(f"Duplicate identifier in {key}")
    return values


def validate_protocol(protocol):
    """Validate common endpoint, assay units, evaluation window and candidate vocabulary."""
    if not isinstance(protocol, dict) or protocol.get("schema") != "tumor-drug-protocol.v1":
        raise ValueError("Expected tumor-drug-protocol.v1")
    if protocol.get("endpoint") != "log1p_volume_change" or protocol.get("objective") != "minimize":
        raise ValueError("The prespecified endpoint must minimize log1p_volume_change using the 1 mm³ reference")
    if protocol.get("measurement") != "tumor_volume_mm3":
        raise ValueError("The protocol requires tumor_volume_mm3 measurements")
    _text(protocol, "disease")
    _text(protocol, "measurement_method")
    _names(protocol, "regimens", minimum=2)
    horizon = positive_number(protocol.get("horizon_days"), "horizon_days")
    window = finite_number(protocol.get("window_days"), "window_days")
    if not 0 <= window < horizon or not math.isfinite(horizon + window):
        raise ValueError("window_days must be nonnegative and smaller than horizon_days")
    return dict(protocol)


def _randomization(data, eligible):
    if data is None:
        return None
    if not isinstance(data, dict) or data.get("origin") != "trial_randomization":
        raise ValueError("Assignment probabilities must come from trial_randomization")
    reference = _text(data, "source_ref")
    assigned = _text(data, "assigned_regimen")
    if assigned not in eligible:
        raise ValueError("assigned_regimen must match a documented eligible arm")
    values = data.get("probabilities")
    if len(eligible) < 2 or not isinstance(values, dict) or set(values) != set(eligible):
        raise ValueError("Trial probabilities must cover exactly the eligible randomized arms")
    probabilities = {arm: positive_number(values[arm], "assignment probability") for arm in eligible}
    if any(p >= 1 for p in probabilities.values()) or not math.isclose(
        math.fsum(probabilities.values()), 1, rel_tol=0, abs_tol=1e-8
    ):
        raise ValueError("Assignment probabilities must sum to one")
    return {"origin": "trial_randomization", "source_ref": reference,
            "assigned_regimen": assigned, "probabilities": probabilities}


def _episode(row, protocol, role):
    if not isinstance(row, dict) or row.get("evidence_class") != "observed":
        raise ValueError("Each episode requires observed evidence")
    patient, sample = _text(row, "patient_id"), _text(row, "sample_id")
    decision = finite_number(row.get("decision_day"), "decision_day")
    prior = finite_number(row.get("pre_day"), "pre_day")
    baseline = finite_number(row.get("baseline_day"), "baseline_day")
    eligibility = finite_number(row.get("eligibility_day"), "eligibility_day")
    if row.get("baseline_known_predecision") is not True:
        raise ValueError("Both pre-exposure measurements must be known before the decision")
    if not (prior < baseline == decision and eligibility <= decision):
        raise ValueError("Require earlier observation, predecision eligibility and a baseline on the decision day")
    pre_days = positive_number(baseline - prior, "pre_days")
    prior_burden = positive_number(row.get("pre_volume_mm3"), "pre_volume_mm3")
    baseline_burden = positive_number(row.get("baseline_volume_mm3"), "baseline_volume_mm3")
    eligible = sorted(_names(row, "eligible_regimens"))
    if not set(eligible).issubset(protocol["regimens"]):
        raise ValueError("Eligible candidates must be registered")
    design = _randomization(row.get("randomization"), eligible)
    if role == "source" and design is not None:
        raise ValueError("randomization is a validation-only policy evaluation field")
    if "exposure_day" not in row or "observed_regimen" not in row:
        raise ValueError("Supply both exposure_day and observed_regimen, explicitly null when unobserved")
    delay, regimen, factual_exclusion = None, None, None
    if row["exposure_day"] is None:
        if not design or row["observed_regimen"] is not None:
            raise ValueError("Only randomized validation permits no documented initiation")
        factual_exclusion = "no_documented_initiation"
    else:
        exposure = finite_number(row["exposure_day"], "exposure_day")
        regimen = _text(row, "observed_regimen")
        delay = finite_number(exposure - decision, "exposure_delay_days")
        if delay < 0 or (not design and (delay != 0 or regimen not in eligible)):
            raise ValueError("Factual episodes require an eligible regimen initiated on the decision day")
        if delay > 0:
            factual_exclusion = "delayed_initiation"
        elif regimen not in eligible:
            factual_exclusion = "received_regimen_outside_candidates"
    refs = row.get("source_refs")
    if not isinstance(refs, dict) or set(refs) != {"prior", "baseline", "eligibility", "exposure", "outcome"}:
        raise ValueError("Provide source_refs for prior, baseline, eligibility, exposure and outcome")
    for key in ("prior", "baseline", "eligibility"):
        _text(refs, key)
    if regimen is not None or refs["exposure"] is not None:
        _text(refs, "exposure")
    if "outcome_volume_mm3" not in row or "outcome_day" not in row:
        raise ValueError("Supply outcome fields explicitly, using null when unavailable")
    followup_burden, followup_days = None, None
    if row["outcome_volume_mm3"] is None:
        if role == "source" or row["outcome_day"] is not None or refs["outcome"] is not None:
            raise ValueError("Only validation permits an unobserved outcome with null date, volume and source")
    else:
        _text(refs, "outcome")
        followup_burden = finite_number(row["outcome_volume_mm3"], "outcome_volume_mm3")
        if followup_burden < 0:
            raise ValueError("outcome_volume_mm3 must be nonnegative")
        day = finite_number(row["outcome_day"], "outcome_day")
        # A randomized outcome is defined from decision even after crossover, delay or noninitiation.
        followup_days = positive_number(day - decision, "followup_days")
        if abs(followup_days - protocol["horizon_days"]) > protocol["window_days"] + HORIZON_ROUNDOFF_DAYS:
            raise ValueError("The observed outcome falls outside the prespecified evaluation window")
    return {"patient": patient, "sample": sample, "prior_burden": prior_burden,
            "baseline_burden": baseline_burden, "pre_days": pre_days, "eligible_regimens": eligible,
            "regimen": regimen, "followup_burden": followup_burden, "followup_days": followup_days,
            "exposure_delay_days": delay, "factual_exclusion": factual_exclusion,
            "source_refs": dict(refs), "randomization": design}


def validate_cohort(cohort, protocol, *, role):
    """Normalize one episode per patient. Source learning requires observed outcomes."""
    validate_protocol(protocol)
    if role not in {"source", "validation"}:
        raise ValueError("role must be source or validation")
    if not isinstance(cohort, dict) or cohort.get("schema") != "tumor-drug-cohort.v1":
        raise ValueError("Expected tumor-drug-cohort.v1")
    for key in ("cohort_id", "release_id", "patient_namespace", "source_ref"):
        _text(cohort, key)
    _names(cohort, "origin_ids")
    if not re.fullmatch(r"[a-f0-9]{64}", _text(cohort, "source_sha256")):
        raise ValueError("source_sha256 must identify the original release with a lowercase SHA-256 digest")
    if any(cohort.get(field) != protocol[field] for field in ("disease", "measurement", "measurement_method")):
        raise ValueError("Cohort disease, tumor measurement and measurement method must match the prespecified protocol")
    if not isinstance(cohort.get("rows"), list) or not cohort["rows"]:
        raise ValueError("The cohort requires at least one measured episode")
    rows = [_episode(row, protocol, role) for row in cohort["rows"]]
    patients = {row["patient"].casefold() for row in rows}
    if len(patients) != len(rows):
        raise ValueError("Only one episode per canonical patient is supported")
    return sorted(rows, key=lambda row: row["patient"])


def validate_cohorts(source, validation, protocol):
    """Reject re-releases, ambiguous namespaces and any patient reused across cohorts."""
    train = validate_cohort(source, protocol, role="source")
    test = validate_cohort(validation, protocol, role="validation")
    if source["patient_namespace"] != validation["patient_namespace"]:
        raise ValueError("A common canonical patient_namespace is required for overlap checks")
    for key in ("cohort_id", "release_id", "source_sha256"):
        if source[key].casefold() == validation[key].casefold():
            raise ValueError(f"Cohorts share {key}")
    if {s.casefold() for s in source["origin_ids"]} & {s.casefold() for s in validation["origin_ids"]}:
        raise ValueError("Cohorts share underlying study origin_ids")
    if {r["patient"].casefold() for r in train} & {r["patient"].casefold() for r in test}:
        raise ValueError("Overlapping canonical patients in source and validation cohorts")
    return train, test


def load_cohort(path):
    """Load a curated release, optionally hashing the local source archive it declares."""
    path = Path(path)
    cohort = json.loads(path.read_bytes())
    if not isinstance(cohort, dict):
        raise ValueError("A cohort release must be a JSON object")
    if "raw_source_path" in cohort:
        raw = path.parent / _text(cohort, "raw_source_path")
        if file_sha256(raw) != _text(cohort, "source_sha256"):
            raise ValueError("The original raw source archive differs from source_sha256")
    return cohort


def read_pair(source_path, validation_path, protocol):
    """Load curated JSON snapshots and return independent, normalized cohorts."""
    source = load_cohort(source_path)
    validation = load_cohort(validation_path)
    return validate_cohorts(source, validation, protocol)
