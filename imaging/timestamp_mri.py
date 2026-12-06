"""Attach nonclinical generated toy MRI artifacts to longitudinal case timestamps.

The artifact paths describe reusable synthetic volumes, not acquired patient images.
Only resources carrying this module's provenance marker are replaced on reruns.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import time

STATUSES = ("stable", "progressed", "regressed")
MARKER = "urn:onkorag:timestamp-toy-mri"
DEFAULT_ARTIFACT_DIR = Path("data/public-mri-corpus/vae-output")


def subtype_index(case_id: str, subtype_count: int = 4) -> int:
    if not case_id or subtype_count < 1:
        raise ValueError("A case ID and positive subtype count are required")
    return int.from_bytes(hashlib.sha256(case_id.encode("utf-8")).digest()[:8], "big") % subtype_count


def disease_status(current: float, previous: float | None) -> str:
    if not math.isfinite(current) or (previous is not None and not math.isfinite(previous)):
        raise ValueError("Finite progression fractions are required")
    if previous is None or current == previous:
        return "stable"
    return "progressed" if current > previous else "regressed"


def _imaging_study(patient_id: str, point: dict, mri: dict) -> dict:
    study_id = mri["imaging_study_id"]
    return {
        "resourceType": "ImagingStudy",
        "id": study_id,
        "status": "draft",
        "subject": {"reference": "Patient/" + patient_id},
        "started": point["timestamp"],
        "description": "Generated toy MRI from a conditional 3D VAE; not patient anatomy or a clinical image.",
        "extension": [
            {"url": MARKER, "valueBoolean": True},
            {"url": "urn:onkorag:synthetic", "valueBoolean": True},
            {"url": "urn:onkorag:observed", "valueBoolean": False},
            {"url": "urn:onkorag:timestamp", "valueDateTime": point["timestamp"]},
            {"url": "urn:onkorag:mri-volume", "valueString": mri["volume_path"]},
            {"url": "urn:onkorag:mri-tumor-mask", "valueString": mri["mask_path"]},
            {"url": "urn:onkorag:mri-status", "valueString": mri["status"]},
            {"url": "urn:onkorag:mri-subtype", "valueString": mri["subtype"]},
        ],
        "meta": {"tag": [
            {"system": "urn:onkorag:provenance", "code": "generated-toy-mri"},
            {"system": "urn:onkorag:provenance", "code": "not-observed"},
            {"system": "urn:onkorag:provenance", "code": "nonclinical-research-only"},
        ]},
    }


def attach_timestamp_mri(case: dict, artifact_dir: Path = DEFAULT_ARTIFACT_DIR) -> dict:
    """Return a modified deep copy; the source case is never mutated."""
    result = deepcopy(case)
    timeline = result.get("timeline")
    bundle = result.get("bundle")
    if not isinstance(result.get("case_id"), str) or not isinstance(timeline, list) or not timeline:
        raise ValueError("A case with a nonempty timeline is required")
    if not isinstance(bundle, dict) or not isinstance(bundle.get("entry"), list):
        raise ValueError("A FHIR bundle with entries is required")
    patients = [entry.get("resource", {}) for entry in bundle["entry"]
                if entry.get("resource", {}).get("resourceType") == "Patient"]
    if len(patients) != 1 or not patients[0].get("id"):
        raise ValueError("Exactly one identified Patient is required")
    subtype = subtype_index(result["case_id"])
    generated = []
    previous = None
    for position, point in enumerate(timeline):
        if not isinstance(point, dict) or point.get("index") != position or not point.get("timestamp"):
            raise ValueError("Timeline points must have consecutive indices and timestamps")
        status = disease_status(point["progression_fraction"], previous)
        previous = point["progression_fraction"]
        stem = f"toy-mri-{status}-{subtype:04d}"
        volume_path = artifact_dir / (stem + ".npy")
        mask_path = artifact_dir / (stem + "-mask.npy")
        study_id = f"toy-mri-{result['case_id']}-{position}"
        point["mri"] = {
            "imaging_study_id": study_id,
            "volume_path": volume_path.as_posix(),
            "mask_path": mask_path.as_posix(),
            "subtype_index": subtype,
            "subtype": f"subtype-{subtype:04d}",
            "status": status,
            "synthetic": True,
            "observed": False,
            "clinical_image": False,
            "provenance": {
                "kind": "generated_toy_mri_nonclinical_research_only",
                "architecture": "conditional_convolutional_3d_vae",
                "training_data": "deidentified_public_breast_mri",
                "patient_anatomy": False,
                "boundary_condition": "explicit_geometric_status_rule",
            },
        }
        generated.append(_imaging_study(patients[0]["id"], point, point["mri"]))
    bundle["entry"] = [entry for entry in bundle["entry"]
                       if not (entry.get("resource", {}).get("resourceType") == "ImagingStudy"
                               and any(ext.get("url") == MARKER
                                       for ext in entry["resource"].get("extension", [])))]
    bundle["entry"].extend({"resource": resource} for resource in generated)
    return result


def write_json_atomic(path: Path, value: dict) -> None:
    encoded = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                     prefix=path.name + ".", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
    for attempt in range(5):
        try:
            os.replace(temporary, path)
            break
        except PermissionError:
            if attempt == 4:
                temporary.unlink(missing_ok=True)
                raise
            time.sleep(0.05 * (attempt + 1))


def materialize(cohort_dir: Path, project_root: Path) -> dict:
    case_paths = sorted((cohort_dir / "cases").glob("*.json"))
    if not case_paths:
        raise ValueError("No longitudinal cases found")
    artifact_dir = DEFAULT_ARTIFACT_DIR
    training_path = project_root / artifact_dir / "manifest.json"
    training = json.loads(training_path.read_text(encoding="utf-8")) if training_path.is_file() else {}
    history = training.get("history", [])
    lifecycle_path = project_root / "data/vultr-boltz-lifecycle.json"
    lifecycle = json.loads(lifecycle_path.read_text(encoding="utf-8")) if lifecycle_path.is_file() else {}
    statuses, subtypes = Counter(), Counter()
    timestamps = 0
    for path in case_paths:
        source = json.loads(path.read_text(encoding="utf-8"))
        updated = attach_timestamp_mri(source, artifact_dir)
        for point in updated["timeline"]:
            for key in ("volume_path", "mask_path"):
                if not (project_root / point["mri"][key]).is_file():
                    raise FileNotFoundError(project_root / point["mri"][key])
            statuses[point["mri"]["status"]] += 1
            subtypes[point["mri"]["subtype"]] += 1
        timestamps += len(updated["timeline"])
        write_json_atomic(path, updated)
    coverage = {
        "status": "complete",
        "patients": len(case_paths),
        "timestamps": timestamps,
        "linked_scans": timestamps,
        "statuses": dict(sorted(statuses.items())),
        "subtypes": dict(sorted(subtypes.items())),
        "reusable_volume_artifacts": len([p for p in (project_root / artifact_dir).glob("toy-mri-*.npy")
                                          if not p.name.endswith("-mask.npy")]),
        "observed_images": 0,
        "clinical_images": 0,
        "synthetic": True,
        "provenance": {
            "kind": "generated_toy_mri_not_acquired_patient_imaging",
            "training": "conditional_3d_vae_on_full_volume_deidentified_public_breast_mri",
            "training_samples": training.get("real_life_training_samples"),
            "epochs": len(history),
            "training_loss": history[-1].get("training_loss") if history else None,
            "surrounding_tissue_included": True,
            "gpu_instance_destroyed": lifecycle.get("phase") == "destroyed",
            "boundary_condition": "stable_unchanged_progressed_grows_regressed_shrinks",
            "patient_anatomy": False,
            "diagnostic_use": False,
        },
    }
    write_json_atomic(cohort_dir / "mri-coverage.json", coverage)
    return coverage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, default=Path("experiments/evidence-variants-longitudinal"))
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    print(json.dumps(materialize(args.cohort, args.project_root), indent=2))


if __name__ == "__main__":
    main()
