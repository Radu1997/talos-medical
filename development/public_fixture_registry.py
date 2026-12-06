"""Register the public KRAS example and keep it out of patient-level splits."""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from urllib.parse import unquote

PROJECT_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_ID = "public-genome-complex-kras"
MANIFEST_RELATIVE_PATH = f"data/{FIXTURE_ID}/public-manifest.json"
REPORT_RELATIVE_PATH = f"data/{FIXTURE_ID}/result/report.json"
REGISTRY_RELATIVE_PATH = f"data/{FIXTURE_ID}/validation-fixture.json"
PUBLIC_PROVENANCE_IDS = (
    "NC_000012.12",
    "https://www.ncbi.nlm.nih.gov/clinvar/variation/12582/",
)
PATIENT_EXCLUSIONS = {
    "patient_training": True,
    "patient_calibration": True,
    "patient_test": True,
    "patient_labels": True,
    "patient_outcomes": True,
}
VERIFICATION_LIMITATION = (
    "Checks explicit fixture IDs, paths, public provenance IDs, and registered "
    "artifact hashes; opaque aliases or unlinked content copies cannot be excluded."
)

_PARTITIONS = {
    "train",
    "training",
    "calibration",
    "claim_calibration",
    "test",
    "validation",
    "train_test",
}
_RECORD_FIELDS = ("split", "partition")
_RECORD_CONTAINERS = ("records", "seeds", "cases", "entries", "items")
_ASSIGNMENT_CONTAINERS = ("assignment", "assignments", "public_lineage_assignments")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build_fixture_registration(root: str | Path = PROJECT_ROOT) -> dict[str, Any]:
    """Build a deterministic registration from the public source artifacts."""
    root = Path(root)
    manifest_path = root / MANIFEST_RELATIVE_PATH
    report_path = root / REPORT_RELATIVE_PATH
    manifest = _read_json(manifest_path)
    if not isinstance(manifest, dict):
        raise ValueError("Public fixture manifest must be a JSON object")
    source = manifest.get("source")
    specimen = manifest.get("specimen_context")
    if not isinstance(source, str) or not source:
        raise ValueError("Public fixture provenance source is missing")
    if not isinstance(specimen, dict) or specimen.get("type") != "public example, no specimen measured":
        raise ValueError("Public fixture must explicitly declare that no specimen was measured")
    return {
        "schema_version": 1,
        "fixture_id": FIXTURE_ID,
        "fixture_role": "engineering_scientific_validation_fixture",
        "scope": "outside_patient_cohort",
        "allowed_use": "validation_only",
        "provenance": {
            "origin": "public",
            "source": source,
            "public_ids": list(PUBLIC_PROVENANCE_IDS),
            "specimen_context": specimen,
        },
        "manifest_path": MANIFEST_RELATIVE_PATH,
        "manifest_sha256": _sha256(manifest_path),
        "report_path": REPORT_RELATIVE_PATH,
        "report_sha256": _sha256(report_path),
        "patient_cohort_member": False,
        "patient_label": False,
        "measured_patient_outcome": False,
        "exclusions": dict(PATIENT_EXCLUSIONS),
    }


def write_fixture_registration(root: str | Path = PROJECT_ROOT) -> dict[str, Any]:
    """Generate only validation-fixture.json; source artifacts are never rewritten."""
    root = Path(root)
    registration = build_fixture_registration(root)
    output = root / REGISTRY_RELATIVE_PATH
    output.write_text(
        json.dumps(registration, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return registration


def validate_fixture_registration(root: str | Path = PROJECT_ROOT) -> dict[str, Any]:
    """Fail closed unless the saved registry exactly matches current source hashes and policy."""
    expected = build_fixture_registration(root)
    saved = _read_json(Path(root) / REGISTRY_RELATIVE_PATH)
    if saved != expected:
        raise ValueError("Saved public fixture registry is stale or policy-inconsistent")
    return saved


def _partition_key(key: Any) -> bool:
    if not isinstance(key, str):
        return False
    normalized = key.casefold().replace("-", "_")
    for suffix in ("_patients", "_cases", "_ids"):
        normalized = normalized.removesuffix(suffix)
    return normalized in _PARTITIONS


def _partitioned_records(value: Any) -> bool:
    return bool(value) and isinstance(value, list) and all(
        isinstance(row, dict) and any(field in row for field in _RECORD_FIELDS)
        for row in value
    )


def _assignment_map(value: Any) -> bool:
    return bool(value) and isinstance(value, dict) and all(
        isinstance(partition, str)
        and partition.casefold().replace("-", "_") in _PARTITIONS
        for partition in value.values()
    )


def _schema_kind(document: Any) -> str:
    if _partitioned_records(document):
        return "record_list"
    if not isinstance(document, dict):
        return "unsupported"
    if any(_partition_key(key) for key in document):
        return "direct_partitions"
    if isinstance(document.get("splits"), dict) and any(
        _partition_key(key) for key in document["splits"]
    ):
        return "nested_partitions"
    if any(_partitioned_records(document.get(key)) for key in _RECORD_CONTAINERS):
        return "partitioned_records"
    if any(_assignment_map(document.get(key)) for key in _ASSIGNMENT_CONTAINERS):
        return "assignment_map"
    return "unsupported"


def _json_pointer_token(value: Any) -> str:
    return str(value).replace("~", "~0").replace("/", "~1")


def _walk_strings(value: Any, pointer: str = ""):
    if isinstance(value, dict):
        for key, item in value.items():
            child = f"{pointer}/{_json_pointer_token(key)}"
            if isinstance(key, str):
                yield child, key
            yield from _walk_strings(item, child)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _walk_strings(item, f"{pointer}/{index}")
    elif isinstance(value, str):
        yield pointer, value


def _fixture_markers(registration: Mapping[str, Any]) -> tuple[str, ...]:
    if registration.get("allowed_use") != "validation_only":
        raise ValueError("Fixture registry must be validation_only")
    provenance = registration.get("provenance")
    exclusions = registration.get("exclusions")
    if not isinstance(provenance, Mapping) or provenance.get("origin") != "public":
        raise ValueError("Fixture registry must have public provenance")
    if not isinstance(exclusions, Mapping) or any(
        exclusions.get(key) is not True for key in PATIENT_EXCLUSIONS
    ):
        raise ValueError("Fixture registry must explicitly exclude every patient-level use")
    if any(registration.get(key) is not False for key in (
        "patient_cohort_member", "patient_label", "measured_patient_outcome"
    )):
        raise ValueError("Fixture registry must deny patient labels, outcomes, and cohort membership")
    fixture_id = registration.get("fixture_id")
    manifest_path = registration.get("manifest_path")
    if not isinstance(fixture_id, str) or not fixture_id:
        raise ValueError("Fixture registry ID is missing")
    if not isinstance(manifest_path, str) or not manifest_path:
        raise ValueError("Fixture registry manifest path is missing")
    markers = {fixture_id.casefold(), manifest_path.casefold(), Path(manifest_path).name.casefold()}
    public_ids = provenance.get("public_ids")
    if not public_ids or not isinstance(public_ids, list) or not all(
        isinstance(item, str) for item in public_ids
    ):
        raise ValueError("Fixture registry public provenance IDs are missing")
    for item in public_ids:
        if item:
            markers.update((item.casefold(), item.rstrip("/").casefold()))
    for key in ("manifest_sha256", "report_sha256"):
        digest = registration.get(key)
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"Fixture registry {key} is missing or invalid")
        markers.add(digest)
    return tuple(sorted(markers))


def _failure(message: str, *, schema: str = "unavailable") -> dict[str, Any]:
    return {
        "valid": False,
        "status": "fail",
        "schema": schema,
        "matches": [],
        "errors": [message],
        "limitation": VERIFICATION_LIMITATION,
    }


def validate_split_manifest(
    split_manifest: str | Path | Mapping[str, Any] | list[Any],
    *,
    registration: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Read-only fail-closed check for explicit public-fixture references in a split manifest."""
    try:
        if isinstance(split_manifest, (str, Path)):
            document = _read_json(Path(split_manifest))
        else:
            document = split_manifest
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return _failure(f"Cannot read split manifest: {exc}")

    schema = _schema_kind(document)
    try:
        if registration is None:
            registration = validate_fixture_registration()
        markers = _fixture_markers(registration)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        return _failure(f"Cannot establish fixture exclusion policy: {exc}", schema=schema)

    matches = []
    for pointer, text in _walk_strings(document):
        normalized = unquote(text).replace("\\", "/").casefold()
        for marker in markers:
            if marker in normalized:
                matches.append({"json_path": pointer, "marker": marker, "value": text})
    errors = []
    if schema == "unsupported":
        errors.append("Unsupported split-manifest schema; an explicit adapter is required")
    if matches:
        errors.append("Public validation fixture reference found in a patient-level split manifest")
    return {
        "valid": not errors,
        "status": "pass" if not errors else "fail",
        "schema": schema,
        "matches": matches,
        "errors": errors,
        "limitation": VERIFICATION_LIMITATION,
    }


if __name__ == "__main__":
    print(json.dumps(write_fixture_registration(), indent=2, sort_keys=True))
