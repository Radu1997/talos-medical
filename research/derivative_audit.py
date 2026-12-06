"""Pure, fail-closed audits for derivative longitudinal timestamp bundles.

The auditor never writes cohorts, starts training, or promotes derivative values to
observed patient facts.  It accepts generated case payloads (``bundle`` plus
``timeline``) or normalized audit records with resource IDs/counts.  Source bundles
are hashed as canonical JSON; normalized source descriptors are explicitly reported
as declared rather than recomputed.
"""
from collections import Counter
from collections.abc import Iterable, Mapping
import hashlib
import json
import re


DEFAULT_CASE_COUNT = 128
DEFAULT_TIMESTAMP_COUNT = 10
SPLIT_NAMES = ("training", "calibration", "test")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _canonical_sha256(value):
    body = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _bundle_resources(bundle):
    if not isinstance(bundle, Mapping) or bundle.get("resourceType") != "Bundle":
        raise ValueError("FHIR Bundle required")
    entries = bundle.get("entry", [])
    if not isinstance(entries, list):
        raise ValueError("Bundle.entry must be a list")
    resources = []
    for entry in entries:
        resource = entry.get("resource") if isinstance(entry, Mapping) else None
        if not isinstance(resource, Mapping):
            raise ValueError("every bundle entry must contain a resource")
        if not _text(resource.get("resourceType")) or not _text(resource.get("id")):
            raise ValueError("every resource requires resourceType and id")
        resources.append(resource)
    return resources


def _resource_counter(resources):
    return Counter((resource["resourceType"], resource["id"]) for resource in resources)


def _id_counter(value):
    """Normalize ``Type/id`` strings, resource rows, or ``{Type: [id]}`` maps."""
    rows = []
    if isinstance(value, Mapping):
        for resource_type, identifiers in value.items():
            if not _text(resource_type) or isinstance(identifiers, (str, bytes)) or not isinstance(identifiers, Iterable):
                raise ValueError("resource ID maps require resource types and ID lists")
            for identifier in identifiers:
                if not _text(identifier):
                    raise ValueError("resource IDs must be nonempty strings")
                rows.append((resource_type, identifier))
        return Counter(rows)
    if isinstance(value, (str, bytes)) or not isinstance(value, Iterable):
        raise ValueError("resource IDs must be an iterable")
    for item in value:
        if isinstance(item, Mapping):
            resource_type, identifier = item.get("resourceType"), item.get("id")
        elif _text(item):
            resource_type, separator, identifier = item.partition("/")
            if not separator:
                resource_type, identifier = "", resource_type
        else:
            raise ValueError("resource IDs must be strings or resource rows")
        if not isinstance(resource_type, str) or not _text(identifier):
            raise ValueError("invalid resource identity")
        rows.append((resource_type, identifier))
    return Counter(rows)


def _check_declared_counts(declared, actual, code, errors):
    if isinstance(declared, bool):
        errors.append((code, "resource counts must be nonnegative integers"))
        return
    if isinstance(declared, int):
        if declared < 0 or declared != sum(actual.values()):
            errors.append((code, "declared total resource count does not match resource IDs"))
        return
    if not isinstance(declared, Mapping):
        errors.append((code, "resource counts are required for normalized audit records"))
        return
    converted = {}
    for resource_type, count in declared.items():
        if not _text(resource_type) or isinstance(count, bool) or not isinstance(count, int) or count < 0:
            errors.append((code, "resource counts must be nonnegative integers by resource type"))
            return
        converted[resource_type] = count
    expected = Counter()
    for (resource_type, _), count in actual.items():
        expected[resource_type] += count
    if Counter(converted) != expected:
        errors.append((code, "declared resource counts do not match resource IDs"))


def _source_view(source, errors):
    if isinstance(source, Mapping) and source.get("resourceType") == "Bundle":
        try:
            resources = _bundle_resources(source)
            return _resource_counter(resources), _canonical_sha256(source), "recomputed_match"
        except (TypeError, ValueError) as exc:
            errors.append(("invalid_source", str(exc)))
            return Counter(), None, "invalid"
    if not isinstance(source, Mapping):
        errors.append(("invalid_source", "source bundle or normalized source descriptor required"))
        return Counter(), None, "invalid"
    digest = source.get("sha256") or source.get("source_sha256")
    if not _text(digest) or not _SHA256.fullmatch(digest):
        errors.append(("invalid_source_sha256", "source descriptor requires a lowercase SHA256 digest"))
        digest = None
    try:
        counter = _id_counter(source.get("resource_ids"))
    except (TypeError, ValueError) as exc:
        errors.append(("invalid_source", str(exc)))
        return Counter(), digest, "invalid"
    _check_declared_counts(source.get("resource_counts"), counter, "source_resource_counts_mismatch", errors)
    return counter, digest, "declared_match"


def _derivative_view(record, errors):
    bundle = record.get("bundle")
    if bundle is None and record.get("resourceType") == "Bundle":
        bundle = record
    if bundle is not None:
        try:
            resources = _bundle_resources(bundle)
            return _resource_counter(resources), resources
        except (TypeError, ValueError) as exc:
            errors.append(("invalid_derivative_resources", str(exc)))
            return Counter(), []
    identifiers = record.get("derivative_resource_ids", record.get("resource_ids"))
    try:
        counter = _id_counter(identifiers)
    except (TypeError, ValueError) as exc:
        errors.append(("invalid_derivative_resources", str(exc)))
        return Counter(), None
    declared = record.get("derivative_resource_counts", record.get("resource_counts"))
    _check_declared_counts(declared, counter, "derivative_resource_counts_mismatch", errors)
    return counter, None


def _provenance_value(record, key):
    value = record.get(key)
    provenance = record.get("provenance")
    if value is None and isinstance(provenance, Mapping):
        value = provenance.get(key)
    return value


def _tag_codes(resource):
    meta = resource.get("meta")
    tags = meta.get("tag", []) if isinstance(meta, Mapping) else []
    if not isinstance(tags, list):
        return set()
    return {
        tag.get("code", "").casefold().replace("_", "-")
        for tag in tags
        if isinstance(tag, Mapping) and isinstance(tag.get("code"), str)
    }


def _new_resource_label_errors(resource):
    provenance = resource.get("provenance")
    provenance = provenance if isinstance(provenance, Mapping) else {}
    tags = _tag_codes(resource)
    synthetic = any(
        row.get(key) is True
        for row in (resource, provenance)
        for key in ("synthetic", "model_derived", "model-derived")
    ) or bool(tags & {"synthetic", "synthetic-longitudinal", "model-derived", "model-generated"})
    observed_claim = any(
        row.get(key) is True
        for row in (resource, provenance)
        for key in ("observed", "observed_at_timestamp", "patient_fact", "clinical_ground_truth")
    ) or bool(tags & {"observed", "patient-observed", "clinical-ground-truth"})
    proposal_only = (
        resource.get("resourceType") == "CarePlan"
        and resource.get("status") == "draft"
        and resource.get("intent") == "proposal"
    )
    not_observed = any(
        row.get(key) is False
        for row in (resource, provenance)
        for key in ("observed", "observed_at_timestamp")
    ) or bool(tags & {"not-observed", "synthetic-not-observed", "toy-synthetic-not-observed"}) or proposal_only
    errors = []
    if not synthetic:
        errors.append("new_resource_label_missing")
    if not not_observed:
        errors.append("new_resource_not_observed_missing")
    if observed_claim:
        errors.append("new_resource_observed_claim")
    return errors


def _timestamp_audit(record, expected_count):
    timeline = record.get("timeline")
    timestamps = record.get("timestamps")
    values = timeline if timeline is not None else timestamps
    declared = record.get("timestamp_count")
    errors = []
    if isinstance(values, list):
        count = len(values)
        indices = []
        instants = []
        for point in values:
            if isinstance(point, Mapping):
                if "index" in point:
                    indices.append(point["index"])
                if "timestamp" in point:
                    instants.append(point["timestamp"])
            else:
                instants.append(point)
        if indices:
            expected_indices = list(range(expected_count))
            if any(isinstance(index, bool) or not isinstance(index, int) for index in indices) or sorted(indices) != expected_indices:
                errors.append("timestamp_indices_invalid")
        if instants:
            if any(not _text(instant) for instant in instants):
                errors.append("timestamp_value_invalid")
            elif len(set(instants)) != len(instants):
                errors.append("duplicate_timestamp")
        if declared is not None and (isinstance(declared, bool) or not isinstance(declared, int) or declared != count):
            errors.append("timestamp_count_declaration_mismatch")
    else:
        count = declared if declared is not None else values
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            errors.append("timestamp_count_missing")
            count = 0
    if count != expected_count:
        errors.append("timestamp_count_mismatch")
    return count, errors


def _split_identifiers(values):
    if isinstance(values, (str, bytes)) or not isinstance(values, Iterable):
        raise ValueError("split values must be iterables of case/patient IDs or records")
    identifiers = set()
    for item in values:
        if _text(item):
            identifiers.add(item)
        elif isinstance(item, Mapping):
            found = False
            for key in ("case_id", "patient_id"):
                if _text(item.get(key)):
                    identifiers.add(item[key])
                    found = True
            if not found:
                raise ValueError("split records require case_id or patient_id")
        else:
            raise ValueError("split IDs must be strings or records")
    return identifiers


def _patient_ids(counter):
    return sorted(identifier for (resource_type, identifier), count in counter.items()
                  if resource_type == "Patient" and count)


def audit_derivative_bundles(records, *, sources=None, splits=None,
                             expected_case_count=DEFAULT_CASE_COUNT,
                             expected_timestamp_count=DEFAULT_TIMESTAMP_COUNT):
    """Audit derivative records without modifying them or any source cohort.

    ``records`` contains generated case payloads or normalized audit records.  Raw
    payloads require ``case_id``, ``derivative_id``, ``source_sha256``, ``bundle``
    and ``timeline``.  Normalized records instead use ``derivative_resource_ids``,
    ``derivative_resource_counts``, ``new_resources`` and ``timestamp_count``.

    ``sources`` maps case IDs to source FHIR Bundles or descriptors containing
    ``sha256``, ``resource_ids`` and ``resource_counts``.  A record's ``source``
    descriptor is an equivalent alternative.  All three ``splits`` collections are
    mandatory; derivative cases and patients must be absent from every split.
    """
    for value, name in ((expected_case_count, "expected_case_count"),
                        (expected_timestamp_count, "expected_timestamp_count")):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(name + " must be a positive integer")
    if isinstance(records, (str, bytes, Mapping)) or not isinstance(records, Iterable):
        raise TypeError("records must be an iterable of derivative audit records")
    if sources is not None and not isinstance(sources, Mapping):
        raise TypeError("sources must be a mapping keyed by case_id")

    report = {
        "status": "invalid",
        "valid": False,
        "record_count": 0,
        "case_count": 0,
        "patient_count": 0,
        "derivative_id_count": 0,
        "timestamp_count": 0,
        "expected_case_count": expected_case_count,
        "expected_timestamp_count_per_case": expected_timestamp_count,
        "expected_timestamp_count": expected_case_count * expected_timestamp_count,
        "source_resource_count": 0,
        "preserved_source_resource_count": 0,
        "new_resource_count": 0,
        "errors": [],
        "cases": [],
    }
    case_occurrences = {}
    patient_occurrences = {}
    derivative_occurrences = {}

    for position, record in enumerate(records):
        report["record_count"] += 1
        if not isinstance(record, Mapping):
            report["errors"].append({"code": "invalid_record", "record_index": position,
                                     "detail": "derivative record must be a mapping"})
            continue
        raw_case_id = record.get("case_id")
        case_id = raw_case_id if _text(raw_case_id) else None
        derivative_id = _provenance_value(record, "derivative_id")
        derivative_id = derivative_id if _text(derivative_id) else None
        patient_id = record.get("patient_id") if _text(record.get("patient_id")) else None
        errors = []
        if case_id is None:
            errors.append(("case_id_missing", "case_id must be a nonempty string"))
        else:
            case_occurrences.setdefault(case_id, []).append(position)
            report["case_count"] += case_id not in {case["case_id"] for case in report["cases"]}
        if derivative_id is None:
            errors.append(("derivative_id_missing", "derivative_id must be supplied explicitly"))
        else:
            derivative_occurrences.setdefault(derivative_id, []).append(position)

        source = sources.get(case_id) if sources is not None else None
        if source is None:
            source = record.get("source")
        if source is None:
            errors.append(("source_missing", "source bundle or normalized source descriptor required"))
            source_counter, source_digest, linkage = Counter(), None, "missing"
        else:
            source_counter, source_digest, linkage = _source_view(source, errors)
        derivative_counter, derivative_resources = _derivative_view(record, errors)

        declared_digest = _provenance_value(record, "source_sha256")
        if not _text(declared_digest) or not _SHA256.fullmatch(declared_digest):
            errors.append(("source_sha256_missing", "derivative requires a lowercase source_sha256"))
            linkage = "invalid"
        elif source_digest is None:
            linkage = "invalid"
        elif declared_digest != source_digest:
            errors.append(("source_sha256_mismatch", "derivative source_sha256 does not match its source"))
            linkage = "mismatch"

        source_duplicates = sorted(identity for identity, count in source_counter.items() if count > 1)
        derivative_duplicates = sorted(identity for identity, count in derivative_counter.items() if count > 1)
        if source_duplicates:
            errors.append(("duplicate_source_resource_id", "source resource identities must be unique"))
        if derivative_duplicates:
            errors.append(("duplicate_derivative_resource_id", "derivative resource identities must be unique"))
        for identity, count in source_counter.items():
            if derivative_counter.get(identity, 0) != count:
                errors.append(("source_resource_count_mismatch",
                               "source resource %s/%s is not preserved with its original count" % identity))

        source_patients = _patient_ids(source_counter)
        derivative_patients = _patient_ids(derivative_counter)
        if len(source_patients) > 1 or len(derivative_patients) > 1:
            errors.append(("patient_count_mismatch", "each derivative case requires exactly one patient"))
        inferred_patient = derivative_patients[0] if len(derivative_patients) == 1 else (
            source_patients[0] if len(source_patients) == 1 else None)
        if patient_id is None:
            patient_id = inferred_patient
        if patient_id is None:
            errors.append(("patient_id_missing", "patient_id or one Patient resource is required"))
        else:
            patient_occurrences.setdefault(patient_id, []).append(case_id if case_id is not None else position)
            for candidate in (source_patients, derivative_patients):
                if len(candidate) == 1 and candidate[0] != patient_id:
                    errors.append(("patient_id_mismatch", "patient_id differs between derivative and source"))
        if patient_id is not None:
            report["patient_count"] += patient_id not in {
                case["patient_id"] for case in report["cases"]
            }

        new_counter = Counter({identity: count for identity, count in derivative_counter.items()
                               if identity not in source_counter})
        if derivative_resources is not None:
            new_resources = [resource for resource in derivative_resources
                             if (resource["resourceType"], resource["id"]) not in source_counter]
        else:
            supplied = record.get("new_resources", [])
            try:
                supplied_counter = _id_counter(supplied)
                if supplied_counter != new_counter:
                    errors.append(("new_resource_inventory_mismatch",
                                   "new_resources must exactly match derivative IDs absent from the source"))
                new_resources = list(supplied)
            except (TypeError, ValueError) as exc:
                errors.append(("new_resource_inventory_mismatch", str(exc)))
                new_resources = []
        for resource in new_resources:
            if isinstance(resource, Mapping):
                for code in _new_resource_label_errors(resource):
                    errors.append((code, "new resource %s/%s failed labeling" %
                                   (resource.get("resourceType", "?"), resource.get("id", "?"))))
            else:
                errors.append(("new_resource_inventory_mismatch", "new resource metadata must be a mapping"))

        timestamp_count, timestamp_errors = _timestamp_audit(record, expected_timestamp_count)
        errors.extend((code, "timestamp audit failed") for code in timestamp_errors)
        report["timestamp_count"] += timestamp_count
        report["source_resource_count"] += sum(source_counter.values())
        report["preserved_source_resource_count"] += sum(
            min(count, derivative_counter.get(identity, 0)) for identity, count in source_counter.items())
        report["new_resource_count"] += sum(new_counter.values())
        if derivative_id is not None:
            report["derivative_id_count"] += derivative_id not in {
                case["derivative_id"] for case in report["cases"]
            }

        case_report = {
            "record_index": position,
            "case_id": case_id,
            "patient_id": patient_id,
            "derivative_id": derivative_id,
            "source_sha256_status": linkage,
            "source_resource_count": sum(source_counter.values()),
            "derivative_resource_count": sum(derivative_counter.values()),
            "new_resource_count": sum(new_counter.values()),
            "timestamp_count": timestamp_count,
            "errors": [code for code, _ in errors],
        }
        report["cases"].append(case_report)
        report["errors"].extend({"code": code, "record_index": position, "case_id": case_id,
                                 "detail": detail} for code, detail in errors)

    for case_id, occurrences in sorted(case_occurrences.items()):
        if len(occurrences) > 1:
            report["errors"].append({"code": "duplicate_case_id", "case_id": case_id,
                                     "detail": "case_id occurs in multiple derivative records"})
    for derivative_id, occurrences in sorted(derivative_occurrences.items()):
        if len(occurrences) > 1:
            report["errors"].append({"code": "duplicate_derivative_id", "derivative_id": derivative_id,
                                     "detail": "derivative_id must be globally unique"})
    for patient_id, occurrences in sorted(patient_occurrences.items()):
        if len(occurrences) > 1:
            report["errors"].append({"code": "patient_reused_across_cases", "patient_id": patient_id,
                                     "detail": "each patient must contribute exactly one derivative case"})

    if report["case_count"] != expected_case_count:
        report["errors"].append({"code": "case_count_mismatch",
                                 "detail": "expected %d unique cases, found %d" %
                                           (expected_case_count, report["case_count"])})
    if report["patient_count"] != expected_case_count:
        report["errors"].append({"code": "patient_count_mismatch",
                                 "detail": "expected %d unique patients, found %d" %
                                           (expected_case_count, report["patient_count"])})
    if report["timestamp_count"] != report["expected_timestamp_count"]:
        report["errors"].append({"code": "cohort_timestamp_count_mismatch",
                                 "detail": "expected %d timestamps, found %d" %
                                           (report["expected_timestamp_count"], report["timestamp_count"])})

    split_ids = {}
    if not isinstance(splits, Mapping):
        report["errors"].append({"code": "split_manifest_missing",
                                 "detail": "training, calibration and test splits are required"})
    else:
        for name in SPLIT_NAMES:
            if name not in splits:
                report["errors"].append({"code": "split_missing", "split": name,
                                         "detail": "required split is absent"})
                split_ids[name] = set()
                continue
            try:
                split_ids[name] = _split_identifiers(splits[name])
            except (TypeError, ValueError) as exc:
                report["errors"].append({"code": "split_invalid", "split": name, "detail": str(exc)})
                split_ids[name] = set()
        for index, left in enumerate(SPLIT_NAMES):
            for right in SPLIT_NAMES[index + 1:]:
                overlap = sorted(split_ids.get(left, set()) & split_ids.get(right, set()))
                if overlap:
                    report["errors"].append({"code": "split_overlap", "splits": [left, right],
                                             "detail": "split identifiers overlap: " + ", ".join(overlap)})
        derivative_ids = set(case_occurrences) | set(patient_occurrences)
        for name in SPLIT_NAMES:
            overlap = sorted(derivative_ids & split_ids.get(name, set()))
            if overlap:
                report["errors"].append({"code": "derivative_split_overlap", "split": name,
                                         "detail": "derivative case/patient IDs overlap split: " + ", ".join(overlap)})

    report["valid"] = not report["errors"]
    report["status"] = "valid" if report["valid"] else "invalid"
    return report
