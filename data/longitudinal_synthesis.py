"""Rule-driven synthetic longitudinal FHIR data for training prototypes only.

The generator never edits measured resources and never estimates clinical truth.
It consumes a supervisor-reviewed rule pack whose corpus provenance, units,
bounds and effect coefficients are explicit.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from onkorag.core.numbers import finite_number as _finite
import random


VERSION = "longitudinal-synthesis/v1"
TIMEPOINT_URL = "urn:onkorag:StructureDefinition/synthetic-timepoint-index"
PROVENANCE = "urn:onkorag:provenance"
CAREPLAN_POINTS = (3, 7)


def _instant(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("start_date must be an ISO date or datetime")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + " must be a nonempty string")
    return value.strip()


def _validate_rules(rule_pack):
    if not isinstance(rule_pack, dict) or rule_pack.get("reviewed") is not True:
        raise ValueError("supervisor-reviewed rule pack required")
    for key in ("id", "version", "source_name", "source_url", "retrieved_at"):
        _text(rule_pack.get(key), key)
    progression = rule_pack.get("progression_curve")
    if not isinstance(progression, list) or len(progression) != 10:
        raise ValueError("progression_curve must contain exactly ten values")
    progression = [_finite(value, "progression value") for value in progression]
    if any(not 0 <= value <= 1 for value in progression):
        raise ValueError("progression values must be in [0,1]")
    if any(b < a for a, b in zip(progression, progression[1:])):
        raise ValueError("progression_curve must be nondecreasing")
    minimum_sample_size = rule_pack.get("minimum_sample_size", 1)
    if isinstance(minimum_sample_size, bool) or not isinstance(minimum_sample_size, int) or minimum_sample_size < 1:
        raise ValueError("minimum_sample_size must be a positive integer")
    biomarkers = rule_pack.get("biomarkers")
    if not isinstance(biomarkers, list) or not biomarkers:
        raise ValueError("biomarkers required")
    seen = set()
    code_units = {}
    cleaned = []
    unavailable = []
    for raw in biomarkers:
        if not isinstance(raw, dict):
            raise ValueError("biomarker rule must be a dict")
        name = _text(raw.get("name"), "biomarker name")
        if name in seen:
            raise ValueError("duplicate biomarker rule")
        seen.add(name)
        sample_size = raw.get("sample_size", 0)
        if isinstance(sample_size, bool) or not isinstance(sample_size, int) or sample_size < 0:
            raise ValueError("sample_size must be a nonnegative integer")
        unsupported = []
        if raw.get("supported") is not True:
            unsupported.append("unsupported_in_source_catalog")
        if sample_size < minimum_sample_size:
            unsupported.append("insufficient_sample_size")
        for flag, reason in (("code_stable", "unstable_code"), ("unit_stable", "unstable_unit"),
                             ("robust_bounds", "robust_bounds_unavailable")):
            if raw.get(flag) is not True:
                unsupported.append(reason)
        if unsupported:
            unavailable.append({"name": name, "reasons": unsupported, "sample_size": sample_size})
            continue
        lo = _finite(raw.get("minimum"), name + " minimum")
        hi = _finite(raw.get("maximum"), name + " maximum")
        baseline = _finite(raw.get("baseline"), name + " baseline")
        if not lo < hi or not lo <= baseline <= hi:
            raise ValueError("invalid bounds or baseline for " + name)
        missing = _finite(raw.get("missing_probability", 0), name + " missing_probability")
        if not 0 <= missing <= 1:
            raise ValueError("missing_probability must be in [0,1]")
        effects = raw.get("careplan_effects")
        if not isinstance(effects, dict) or set(effects) != {"3", "7"}:
            raise ValueError("careplan_effects must define indices 3 and 7")
        system = _text(raw.get("system"), name + " coding system")
        code = _text(raw.get("code"), name + " code")
        unit_code = _text(raw.get("unit_code"), name + " unit_code")
        identity = (system, code)
        if identity in code_units and code_units[identity] != unit_code:
            raise ValueError("conflicting units for stable observation code")
        code_units[identity] = unit_code
        covariance_supported = raw.get("covariance_supported") is True
        loading = _finite(raw.get("correlation_loading", 0), name + " correlation_loading")
        group = raw.get("covariance_group")
        if covariance_supported:
            group = _text(group, name + " covariance_group")
        elif loading != 0 or group not in (None, ""):
            raise ValueError("covariance loading requires explicit source support")
        cleaned.append({
            "name": name,
            "display": _text(raw.get("display"), name + " display"),
            "system": system,
            "code": code,
            "unit": _text(raw.get("unit"), name + " unit"),
            "unit_code": unit_code,
            "category": raw.get("category", "laboratory"),
            "source_id": _text(raw.get("source_id"), name + " source_id"),
            "source_url": _text(raw.get("source_url"), name + " source_url"),
            "sample_size": sample_size,
            "minimum": lo,
            "maximum": hi,
            "baseline": baseline,
            "drift": _finite(raw.get("drift_per_step", 0), name + " drift"),
            "progression": _finite(raw.get("progression_coefficient", 0), name + " progression coefficient"),
            "recovery": _finite(raw.get("recovery_rate", 0), name + " recovery_rate"),
            "noise": _finite(raw.get("noise_sd", 0), name + " noise_sd"),
            "loading": loading,
            "covariance_group": group if covariance_supported else None,
            "missing": missing,
            "effects": {point: _finite(effects[str(point)], name + " careplan effect") for point in CAREPLAN_POINTS},
            "decimals": raw.get("decimals", 1),
        })
        if cleaned[-1]["category"] not in {"laboratory", "vital-signs"}:
            raise ValueError("category must be laboratory or vital-signs")
        if isinstance(cleaned[-1]["decimals"], bool) or not isinstance(cleaned[-1]["decimals"], int) or not 0 <= cleaned[-1]["decimals"] <= 4:
            raise ValueError("decimals must be an integer from 0 to 4")
    if not cleaned:
        raise ValueError("at least one uniformly supported observation is required")
    return progression, cleaned, unavailable


def _plan(patient_id, when, index, rule_pack):
    return {
        "resourceType": "CarePlan",
        "id": "synthetic-plan-" + str(index),
        "status": "draft",
        "intent": "proposal",
        "subject": {"reference": "Patient/" + patient_id},
        "created": when,
        "title": "Synthetic longitudinal review at timepoint " + str(index),
        "description": "Training-only reassessment generated from reviewed aggregate rules; not clinical advice.",
        "meta": {"tag": [
            {"system": PROVENANCE, "code": "synthetic-longitudinal"},
            {"system": PROVENANCE, "code": "reviewed-rule-pack"},
        ]},
        "extension": [
            {"url": TIMEPOINT_URL, "valueInteger": index},
            {"url": "urn:onkorag:synthetic-rule-id", "valueString": rule_pack["id"]},
            {"url": "urn:onkorag:synthetic-source", "valueUrl": rule_pack["source_url"]},
        ],
    }


def generate_longitudinal(bundle, patient_key, start_date, rule_pack, cadence_days=30):
    """Return a copied bundle plus exactly ten synthetic timepoint records."""
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        raise ValueError("FHIR Bundle required")
    patient_key = _text(patient_key, "patient_key")
    if isinstance(cadence_days, bool) or not isinstance(cadence_days, int) or not 1 <= cadence_days <= 365:
        raise ValueError("cadence_days must be an integer from 1 to 365")
    patient_ids = [entry.get("resource", {}).get("id") for entry in bundle.get("entry", [])
                   if entry.get("resource", {}).get("resourceType") == "Patient"]
    if len(patient_ids) != 1 or not isinstance(patient_ids[0], str) or not patient_ids[0]:
        raise ValueError("exactly one identified Patient required")
    progression, rules, unavailable_catalog = _validate_rules(rule_pack)
    start = _instant(start_date)
    output = deepcopy(bundle)
    output.setdefault("entry", [])
    seed_material = json.dumps([VERSION, patient_key, rule_pack["id"], rule_pack["version"]], separators=(",", ":"))
    seed = int(hashlib.sha256(seed_material.encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    patient_id = patient_ids[0]
    state = {rule["name"]: rule["baseline"] for rule in rules}
    timeline = []
    resource_ids = {entry.get("resource", {}).get("id") for entry in output["entry"]}
    for index in range(10):
        when = (start + timedelta(days=cadence_days * index)).isoformat().replace("+00:00", "Z")
        covariance_groups = {rule["covariance_group"] for rule in rules if rule["covariance_group"]}
        group_shocks = {group: rng.gauss(0, 1) for group in sorted(covariance_groups)}
        observation_ids = []
        missing_observations = []
        if index:
            progression_delta = progression[index] - progression[index - 1]
            phase = 7 if index >= 7 else 3 if index >= 3 else None
            for rule in rules:
                previous = state[rule["name"]]
                careplan_effect = rule["effects"].get(phase, 0) if phase else 0
                independent = rng.gauss(0, rule["noise"])
                delta = (rule["drift"] + rule["progression"] * progression_delta + careplan_effect
                         + rule["recovery"] * (rule["baseline"] - previous)
                         + rule["loading"] * group_shocks.get(rule["covariance_group"], 0) + independent)
                state[rule["name"]] = min(rule["maximum"], max(rule["minimum"], previous + delta))
        for rule in rules:
            if rule["missing"] and rng.random() < rule["missing"]:
                missing_observations.append(rule["name"])
                continue
            rid = "synthetic-" + rule["name"].replace("_", "-") + "-t" + str(index)
            if rid in resource_ids:
                raise ValueError("synthetic resource id conflicts with input bundle")
            resource_ids.add(rid)
            value = round(state[rule["name"]], rule["decimals"])
            observation = {
                "resourceType": "Observation",
                "id": rid,
                "status": "final",
                "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": rule["category"]}]}],
                "code": {"coding": [{"system": rule["system"], "code": rule["code"], "display": rule["display"]}]},
                "subject": {"reference": "Patient/" + patient_id},
                "effectiveDateTime": when,
                "valueQuantity": {"value": value, "unit": rule["unit"], "system": "http://unitsofmeasure.org", "code": rule["unit_code"]},
                "meta": {"source": rule["source_url"], "tag": [
                    {"system": PROVENANCE, "code": "synthetic-longitudinal"},
                    {"system": PROVENANCE, "code": "not-observed"},
                ]},
                "extension": [
                    {"url": TIMEPOINT_URL, "valueInteger": index},
                    {"url": "urn:onkorag:synthetic-rule-id", "valueString": rule_pack["id"]},
                    {"url": "urn:onkorag:synthetic-rule-version", "valueString": rule_pack["version"]},
                    {"url": "urn:onkorag:synthetic-source-retrieved", "valueDateTime": rule_pack["retrieved_at"]},
                    {"url": "urn:onkorag:synthetic-observation-source-id", "valueString": rule["source_id"]},
                    {"url": "urn:onkorag:synthetic-source-sample-size", "valueInteger": rule["sample_size"]},
                ],
            }
            output["entry"].append({"resource": observation})
            observation_ids.append(rid)
        plan_id = None
        if index in CAREPLAN_POINTS:
            plan = _plan(patient_id, when, index, rule_pack)
            if plan["id"] in resource_ids:
                raise ValueError("synthetic careplan id conflicts with input bundle")
            resource_ids.add(plan["id"])
            output["entry"].append({"resource": plan})
            plan_id = plan["id"]
        timeline.append({
            "index": index,
            "timestamp": when,
            "progression_fraction": progression[index],
            "observation_ids": observation_ids,
            "missing_observations": missing_observations,
            "careplan_id": plan_id,
        })
    return {
        "bundle": output,
        "timeline": timeline,
        "provenance": {
            "kind": "synthetic_longitudinal_training_data",
            "version": VERSION,
            "rule_id": rule_pack["id"],
            "rule_version": rule_pack["version"],
            "source_name": rule_pack["source_name"],
            "source_url": rule_pack["source_url"],
            "retrieved_at": rule_pack["retrieved_at"],
            "seed_sha256": hashlib.sha256(seed_material.encode()).hexdigest(),
            "timestamps": 10,
            "careplan_indices": list(CAREPLAN_POINTS),
            "supported_observations": [rule["name"] for rule in rules],
            "unavailable_observations": unavailable_catalog,
            "covariance_model": "source-supported one-factor groups only",
            "patient_facts_modified": False,
            "clinical_ground_truth": False,
        },
    }
