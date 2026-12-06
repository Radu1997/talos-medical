"""Strict manifest gate for locally obtained public MRI samples."""

from __future__ import annotations
import hashlib
import re
from pathlib import Path

_SPDX = {"CC-BY-4.0", "CC-BY-SA-4.0", "CC0-1.0", "PDDL-1.0"}
_HEX = re.compile(r"^[0-9a-f]{64}$")


def validate_public_mri_manifest(manifest, root):
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be a dict")
    if manifest.get("schema_version") != "public-mri-manifest-v1":
        raise ValueError("unsupported manifest schema")
    for key in ("dataset_id", "source_url", "license_id", "license_url", "retrieved_at"):
        if not isinstance(manifest.get(key), str) or not manifest[key].strip():
            raise ValueError(f"{key} is required")
    if not manifest["source_url"].startswith("https://") or not manifest["license_url"].startswith(
        "https://"
    ):
        raise ValueError("source and license URLs must use HTTPS")
    if manifest["license_id"] not in _SPDX:
        raise ValueError("license is not approved for this adapter")
    if (
        manifest.get("deidentification", {}).get("status") != "passed"
        or manifest["deidentification"].get("phi_fields_present") != []
    ):
        raise ValueError("de-identification gate failed")
    samples = manifest.get("samples")
    if not isinstance(samples, list) or not samples:
        return {"status": "unavailable", "reason": "no_licensed_local_samples", "samples": []}
    base = Path(root).resolve()
    accepted = []
    for row in samples:
        if not isinstance(row, dict):
            raise ValueError("sample row is invalid")
        rel = row.get("path")
        digest = row.get("sha256")
        if not isinstance(rel, str) or Path(rel).is_absolute() or ".." in Path(rel).parts:
            raise ValueError("sample path escapes corpus root")
        path = (base / rel).resolve()
        if base not in path.parents or path.suffix.lower() != ".npy" or not path.is_file():
            raise ValueError("sample file is unavailable or unsupported")
        if not isinstance(digest, str) or not _HEX.fullmatch(digest):
            raise ValueError("sample digest is invalid")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("sample digest mismatch")
        if row.get("deidentified") is not True or row.get("modality") != "MR":
            raise ValueError("sample metadata gate failed")
        accepted.append({"sample_id": row.get("sample_id"), "path": path, "sha256": digest, "modality": "MR"})
    return {
        "status": "ready",
        "dataset_id": manifest["dataset_id"],
        "license_id": manifest["license_id"],
        "samples": accepted,
        "provenance": {
            "source_url": manifest["source_url"],
            "license_url": manifest["license_url"],
            "retrieved_at": manifest["retrieved_at"],
        },
    }
