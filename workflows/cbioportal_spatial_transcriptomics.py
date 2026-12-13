"""Generate mechanistic spatial RNA only for the cBioPortal/VAE longitudinal cohort.

This adapter never falls back to the SYN-00000 cohort or the newer 2D renderer.
It refuses missing/overwritten cases and missing original VAE artifacts. Source
FHIR and source MRI files are read-only; derived arrays are stored per patient.
"""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np

from onkorag.imaging.spatial_mechanistic import (
    GENE_PANEL, SCHEMA, TransportParameters, biochemical_log2_changes,
    derive_tissue_fields, model_contract, sample_spatial_counts, solve_transport,
    validate_volume_and_mask,
)

ROOT = Path(__file__).resolve().parents[3]
COHORT = ROOT / "experiments/evidence-variants-longitudinal"
MRI_ROOT = ROOT / "data/public-mri-corpus/vae-output"
OUT = COHORT / "spatial-mechanistic"
EXPECTED_COVERAGE_KIND = "generated_toy_mri_not_acquired_patient_imaging"
EXPECTED_TRAINING = "conditional_3d_vae_on_full_volume_deidentified_public_breast_mri"
MRI_PROVENANCE_KIND = "generated_toy_mri_nonclinical_research_only"
STATUSES = ("stable", "progressed", "regressed")


def _identifier(value, name="identifier"):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", value):
        raise ValueError("invalid " + name)
    return value


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def validate_mri_training(mri_root: Path) -> dict:
    """Require the surviving VAE training receipt, not merely lookalike arrays."""
    path = mri_root / "manifest.json"
    if not path.is_file():
        raise FileNotFoundError(
            f"Original high-resolution VAE training manifest is missing: {path}. "
            "Restore data/public-mri-corpus/vae-output; no SYN-cohort fallback is permitted."
        )
    manifest = _json(path)
    if manifest.get("architecture") != "conditional_convolutional_3d_vae":
        raise ValueError("MRI lineage is not the conditional convolutional 3D VAE")
    if not isinstance(manifest.get("real_life_training_samples"), int) or manifest[
            "real_life_training_samples"] < 1 or manifest.get("every_variant_retained") is not True:
        raise ValueError("VAE public-sample and variant-feature provenance is incomplete")
    if manifest.get("clinical_interpretation") is not False:
        raise ValueError("VAE output must be explicitly nonclinical")
    return manifest


def validate_coverage(coverage: dict, expected_patients: int, timestamps_per_case: int) -> None:
    """Reject stale summaries, observed-image claims and the wrong synthetic cohort."""
    if not isinstance(coverage, dict) or coverage.get("status") != "complete":
        raise ValueError("complete original MRI coverage is required")
    expected = {
        "patients": expected_patients, "timestamps": expected_patients * timestamps_per_case,
        "linked_scans": expected_patients * timestamps_per_case,
        "observed_images": 0, "clinical_images": 0, "synthetic": True,
    }
    for key, value in expected.items():
        if coverage.get(key) != value:
            raise ValueError(f"MRI coverage {key} does not match the cBioPortal cohort contract")
    provenance = coverage.get("provenance", {})
    if provenance.get("kind") != EXPECTED_COVERAGE_KIND or provenance.get("training") != EXPECTED_TRAINING:
        raise ValueError("MRI coverage does not identify the requested public-MRI VAE cohort")
    if provenance.get("surrounding_tissue_included") is not True or provenance.get(
            "patient_anatomy") is not False or provenance.get("diagnostic_use") is not False:
        raise ValueError("full-volume, non-patient, nonclinical MRI provenance is required")
    if provenance.get("boundary_condition") != "stable_unchanged_progressed_grows_regressed_shrinks":
        raise ValueError("the explicit MRI tumour-boundary rule is missing")


def _artifact_path(reference, *, project_root: Path, mri_root: Path) -> Path:
    if not isinstance(reference, str) or not reference.strip():
        raise ValueError("MRI artifact path is required")
    supplied = Path(reference)
    candidates = [supplied] if supplied.is_absolute() else [project_root / supplied, mri_root / supplied]
    for candidate in candidates:
        resolved = candidate.resolve()
        if not resolved.is_relative_to(mri_root.resolve()):
            continue
        if not resolved.is_file():
            raise FileNotFoundError(
                f"Original VAE MRI artifact is missing: {resolved}. Restore the VAE output directory; "
                "no replacement MRI will be fabricated."
            )
        return resolved
    raise ValueError("MRI reference must resolve inside the configured original VAE directory")


def _load_artifact(mri: dict, *, project_root: Path, mri_root: Path) -> dict:
    volume_path = _artifact_path(mri.get("volume_path"), project_root=project_root, mri_root=mri_root)
    mask_path = _artifact_path(mri.get("mask_path"), project_root=project_root, mri_root=mri_root)
    volume = np.load(volume_path, allow_pickle=False)
    mask = np.load(mask_path, allow_pickle=False)
    volume, mask = validate_volume_and_mask(volume, mask)
    return {
        "volume": volume.astype(np.float32), "mask": mask.astype(np.uint8),
        "volume_path": _relative(volume_path, project_root),
        "mask_path": _relative(mask_path, project_root),
        "volume_sha256": _sha256(volume_path), "mask_sha256": _sha256(mask_path),
        "shape": list(volume.shape), "tumour_voxels": int(mask.sum()),
        "surrounding_tissue_voxels": int((1 - mask).sum()),
    }


def _status(current: float, previous: float | None) -> str:
    if previous is None or current == previous:
        return "stable"
    return "progressed" if current > previous else "regressed"


def _validate_point(point, case_id: str, position: int, previous: float | None) -> float:
    if not isinstance(point, dict) or point.get("index") != position or not isinstance(
            point.get("timestamp"), str) or not point["timestamp"]:
        raise ValueError("longitudinal points require consecutive indices and timestamps")
    try:
        datetime.fromisoformat(point["timestamp"].replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("invalid longitudinal timestamp") from None
    progression = point.get("progression_fraction")
    if isinstance(progression, bool) or not isinstance(progression, (int, float)) or not math.isfinite(
            progression) or not 0 <= progression <= 1:
        raise ValueError("invalid progression fraction")
    mri = point.get("mri")
    if not isinstance(mri, dict) or mri.get("synthetic") is not True or mri.get(
            "observed") is not False or mri.get("clinical_image") is not False:
        raise ValueError("each timestamp requires explicitly synthetic, nonclinical MRI")
    if mri.get("imaging_study_id") != f"toy-mri-{case_id}-{position}":
        raise ValueError("MRI ImagingStudy linkage does not match the patient timestamp")
    provenance = mri.get("provenance", {})
    if provenance.get("kind") != MRI_PROVENANCE_KIND or provenance.get(
            "architecture") != "conditional_convolutional_3d_vae" or provenance.get(
            "patient_anatomy") is not False:
        raise ValueError("timestamp MRI has the wrong VAE provenance")
    expected_status = _status(progression, previous)
    subtype = int.from_bytes(hashlib.sha256(case_id.encode("utf-8")).digest()[:8], "big") % 4
    if mri.get("status") != expected_status or mri.get("status") not in STATUSES:
        raise ValueError("MRI status does not follow the timestamp boundary condition")
    if mri.get("subtype_index") != subtype or mri.get("subtype") != f"subtype-{subtype:04d}":
        raise ValueError("MRI subtype does not match the original case assignment")
    if Path(str(mri.get("volume_path", ""))).name != f"toy-mri-{expected_status}-{subtype:04d}.npy":
        raise ValueError("MRI filename does not match its status and subtype")
    if Path(str(mri.get("mask_path", ""))).name != f"toy-mri-{expected_status}-{subtype:04d}-mask.npy":
        raise ValueError("MRI mask filename does not match its status and subtype")
    return progression


def load_cohort(cohort_dir: Path = COHORT, *, project_root: Path = ROOT,
                mri_root: Path = MRI_ROOT, expected_patients: int = 128,
                timestamps_per_case: int = 10) -> dict:
    """Load and validate the exact case set before generating any derived output."""
    if isinstance(expected_patients, bool) or not isinstance(expected_patients, int) or expected_patients < 1:
        raise ValueError("expected_patients must be a positive integer")
    if isinstance(timestamps_per_case, bool) or not isinstance(timestamps_per_case, int) or timestamps_per_case < 1:
        raise ValueError("timestamps_per_case must be a positive integer")
    coverage_path = cohort_dir / "mri-coverage.json"
    if not coverage_path.is_file():
        raise FileNotFoundError(f"Original cBioPortal MRI coverage is missing: {coverage_path}")
    coverage = _json(coverage_path)
    validate_coverage(coverage, expected_patients, timestamps_per_case)
    training = validate_mri_training(mri_root)
    paths = sorted((cohort_dir / "cases").glob("*.json"))
    if len(paths) != expected_patients:
        raise ValueError(
            f"Expected {expected_patients} original longitudinal cases, found {len(paths)}. "
            "The source cases may have been overwritten; restore them instead of rebuilding from the SYN cohort."
        )
    cases = []
    artifact_cache = {}
    observed_statuses, observed_subtypes = Counter(), Counter()
    for path in paths:
        case_id = _identifier(path.stem, "case ID")
        case = _json(path)
        if not isinstance(case, dict) or case.get("case_id") != case_id or not isinstance(
                case.get("timeline"), list) or len(case["timeline"]) != timestamps_per_case:
            raise ValueError(f"Original longitudinal timeline is missing or invalid for {case_id}")
        previous = None
        seen_timestamps = set()
        artifacts = []
        for position, point in enumerate(case["timeline"]):
            previous = _validate_point(point, case_id, position, previous)
            if point["timestamp"] in seen_timestamps:
                raise ValueError("duplicate timestamp within a case")
            seen_timestamps.add(point["timestamp"])
            mri = point["mri"]
            identity = (mri["volume_path"], mri["mask_path"])
            if identity not in artifact_cache:
                artifact_cache[identity] = _load_artifact(
                    mri, project_root=project_root, mri_root=mri_root)
            artifact = artifact_cache[identity]
            artifacts.append(artifact)
            observed_statuses[mri["status"]] += 1
            observed_subtypes[mri["subtype"]] += 1
        cases.append({
            "case_id": case_id, "timeline": case["timeline"], "bundle": case.get("bundle"),
            "mri_artifacts": artifacts, "source_case_sha256": _sha256(path),
        })
    if dict(observed_statuses) != coverage.get("statuses") or dict(
            observed_subtypes) != coverage.get("subtypes"):
        raise ValueError("case MRI links do not reproduce the coverage status/subtype counts")
    if len(artifact_cache) != coverage.get("reusable_volume_artifacts"):
        raise ValueError("unique VAE volume count does not match MRI coverage")
    return {
        "cases": cases, "coverage": coverage, "mri_training": training,
        "coverage_sha256": _sha256(coverage_path),
        "mri_training_sha256": _sha256(mri_root / "manifest.json"),
        "unique_mri_artifacts": len(artifact_cache),
    }


def alpha_genome_evidence(dna_patients_dir: Path, case_id: str) -> list[dict]:
    """Read AlphaGenome evidence without inventing a sign from track distances."""
    case_id = _identifier(case_id, "case ID")
    path = dna_patients_dir / (case_id + ".json")
    if not path.is_file():
        return []
    bundle = _json(path)
    resources = [entry.get("resource", {}) for entry in bundle.get("entry", [])]
    by_url = {entry.get("fullUrl"): entry.get("resource", {}) for entry in bundle.get("entry", [])}
    evidence = []
    for resource in resources:
        if resource.get("resourceType") != "Observation" or not str(
                resource.get("code", {}).get("text", "")).startswith("AlphaGenome"):
            continue
        if resource.get("subject", {}).get("reference") != "Patient/" + case_id:
            raise ValueError("AlphaGenome observation patient linkage mismatch")
        gene = None
        for derived in resource.get("derivedFrom", []):
            sequence = by_url.get(derived.get("reference"), {})
            for extension in sequence.get("extension", []):
                if extension.get("url") == "urn:onkorag:gene":
                    gene = extension.get("valueString")
        signed = [extension.get("valueDecimal") for extension in resource.get("extension", [])
                  if extension.get("url") == "urn:onkorag:alphagenome-signed-log2-fold-change"]
        text = resource.get("code", {}).get("text", "")
        if len(signed) == 1:
            effect_type, value = "signed_log2_fold_change", signed[0]
        else:
            effect_type = ("unsigned_mean_absolute_rna_track_difference"
                           if text == "AlphaGenome predicted mean absolute RNA-track difference"
                           else "unsupported_alphagenome_output")
            value = resource.get("valueQuantity", {}).get("value")
        evidence.append({
            "gene": gene, "effect_type": effect_type, "value": value,
            "evidence_id": f"{_relative(path, ROOT)}#Observation/{resource.get('id', 'unknown')}",
            "observed_expression": False,
        })
    return evidence


def boltz_confidence(result_path: Path) -> dict:
    """Extract local pLDDT confidence only; this is not an expression effect."""
    result = _json(result_path)
    gene = result.get("provenance", {}).get("gene")
    residue = result.get("highlight_residue")
    scores = [row["plddt"] / 100 for row in result.get("backbone", [])
              if row.get("residue") == residue and isinstance(row.get("plddt"), (int, float))
              and math.isfinite(row["plddt"]) and 0 <= row["plddt"] <= 100]
    if not isinstance(gene, str) or not gene or not scores:
        raise ValueError("Boltz result lacks gene-linked local pLDDT confidence")
    return {
        "gene": gene, "confidence": float(np.mean(scores)),
        "evidence_id": _relative(result_path, ROOT) + f"#residue/{residue}",
        "model_version": result.get("model_version"),
        "patient_specific": result.get("patient_specific") is True,
        "interpretation": "structure_confidence_only_no_expression_direction_or_kinetics",
    }


def _seed(case_id: str, timestamp: str) -> int:
    return int.from_bytes(hashlib.sha256(
        f"{SCHEMA}|{case_id}|{timestamp}".encode("utf-8")).digest()[:8], "big") & (2**63 - 1)


def _transport(artifact: dict, parameters: TransportParameters, steps: int | None,
               drug_exposed: bool, cache: dict) -> tuple[dict, dict]:
    key = (artifact["volume_sha256"], artifact["mask_sha256"], json.dumps(
        parameters.__dict__, sort_keys=True), steps, drug_exposed)
    if key not in cache:
        seed = int(artifact["volume_sha256"][:15], 16) & (2**63 - 1)
        tissue = derive_tissue_fields(artifact["volume"], artifact["mask"], seed=seed,
                                      parameters=parameters)
        transport = solve_transport(tissue, parameters, drug_exposed=drug_exposed, steps=steps)
        cache[key] = (tissue, transport)
    return cache[key]


def build_patient(loaded_case: dict, *, parameters: TransportParameters | None = None,
                  transport_steps: int | None = None, spot_stride=(4, 8, 8),
                  library_size: int = 1200, regulatory_evidence=(),
                  structural_hypotheses=(), transport_cache: dict | None = None) -> list[dict]:
    """Build every linked timestamp of one already validated original case."""
    parameters = parameters or TransportParameters()
    case_id = _identifier(loaded_case.get("case_id"), "case ID")
    timeline, artifacts = loaded_case.get("timeline"), loaded_case.get("mri_artifacts")
    if not isinstance(timeline, list) or not timeline or not isinstance(artifacts, list) or len(
            artifacts) != len(timeline):
        raise ValueError("use load_cohort to supply validated timeline and VAE artifacts")
    cache = transport_cache if transport_cache is not None else {}
    samples = []
    for point, artifact in zip(timeline, artifacts):
        index, timestamp = point["index"], point["timestamp"]
        mri = point["mri"]
        scenario = point.get("spatial_scenario", {})
        if not isinstance(scenario, dict) or scenario.get("observed", False) is not False:
            raise ValueError("spatial therapy must be an explicitly unobserved scenario")
        drug_exposed = scenario.get("drug_exposed", False)
        if not isinstance(drug_exposed, bool):
            raise ValueError("spatial scenario drug_exposed must be boolean")
        tissue, transport = _transport(artifact, parameters, transport_steps, drug_exposed, cache)
        expression = biochemical_log2_changes(
            tissue, transport, progression_fraction=point["progression_fraction"],
            regulatory_effects=regulatory_evidence, structural_hypotheses=structural_hypotheses,
        )
        spots = sample_spatial_counts(
            tissue, transport, expression["log2_changes"], seed=_seed(case_id, timestamp),
            spot_stride=spot_stride, voxel_size_um=parameters.voxel_size_um,
            library_size=library_size,
        )
        z, y, x = spots["voxel_zyx"].T
        samples.append({
            "schema": SCHEMA, "sample_id": f"{case_id}-t{index:02d}-mechanistic-spatial",
            "specimen_id": f"synthetic-spatial-{case_id}-{index:02d}",
            "patient": case_id, "timestamp_index": index, "timestamp": timestamp,
            "progression_fraction": float(point["progression_fraction"]),
            "mri": {key: mri[key] for key in ("imaging_study_id", "status", "subtype")},
            **artifact, "volume": None, "mask": None,
            "drug_exposed": drug_exposed, "transport": transport,
            "evidence_audit": expression["evidence_audit"],
            "accepted_regulatory_effects": expression["accepted_regulatory_effects"],
            "accepted_structural_hypotheses": expression["accepted_structural_hypotheses"],
            "log2_changes": expression["log2_changes"][:, z, y, x].T.astype(np.float32),
            **spots, "source_case_sha256": loaded_case["source_case_sha256"],
            "observed": False, "clinical_release": False,
            "specimen_interpretation": "computational_specimen_no_physical_biospecimen",
        })
    return samples


def pack_samples(samples: list[dict]) -> dict[str, np.ndarray]:
    """Pack sparse spot matrices, not dense gene-by-volume arrays."""
    if not samples:
        raise ValueError("at least one timestamp is required")
    first = samples[0]
    genes, coordinates = first["genes"], first["voxel_zyx"]
    for sample in samples:
        if sample["patient"] != first["patient"] or sample["genes"] != genes or not np.array_equal(
                sample["voxel_zyx"], coordinates):
            raise ValueError("patient samples must share gene and coordinate geometry")
        if sample["counts"].shape != (len(coordinates), len(genes)):
            raise ValueError("count matrix shape mismatch")
        if sample["observed"] is not False or sample["clinical_release"] is not False:
            raise ValueError("mechanistic samples must remain explicitly nonclinical and unobserved")
    if len({(sample["timestamp_index"], sample["timestamp"]) for sample in samples}) != len(samples):
        raise ValueError("duplicate timestamp linkage")
    order = np.argsort([sample["timestamp_index"] for sample in samples])
    samples = [samples[int(index)] for index in order]
    per_time = {
        "sample_ids": "sample_id", "specimen_ids": "specimen_id", "timestamps": "timestamp",
        "mri_imaging_study_ids": ("mri", "imaging_study_id"), "mri_statuses": ("mri", "status"),
        "mri_subtypes": ("mri", "subtype"), "mri_volume_paths": "volume_path",
        "mri_mask_paths": "mask_path", "mri_volume_sha256": "volume_sha256",
        "mri_mask_sha256": "mask_sha256", "source_case_sha256": "source_case_sha256",
        "evidence_audit_json": None,
    }
    arrays = {
        "schema": np.array(SCHEMA), "patient_id": np.array(first["patient"]),
        "genes": np.array(genes), "voxel_zyx": coordinates.astype(np.int16),
        "coordinates_um": first["coordinates_um"].astype(np.float32),
        "observed": np.array(False), "clinical_release": np.array(False),
        "mri_is_not_patient_anatomy": np.array(True),
        "specimens_are_computational": np.array(True),
        "mri_shape": np.array(first["shape"], dtype=np.int16),
    }
    for name, key in per_time.items():
        if name == "evidence_audit_json":
            values = [json.dumps(sample["evidence_audit"], sort_keys=True, allow_nan=False)
                      for sample in samples]
        elif isinstance(key, tuple):
            values = [sample[key[0]][key[1]] for sample in samples]
        else:
            values = [sample[key] for sample in samples]
        arrays[name] = np.array(values)
    for name, key, dtype in (
        ("timestamp_indices", "timestamp_index", np.int16),
        ("progression_fractions", "progression_fraction", np.float32),
        ("drug_exposed", "drug_exposed", np.bool_),
        ("accepted_regulatory_effects", "accepted_regulatory_effects", np.int16),
        ("accepted_structural_hypotheses", "accepted_structural_hypotheses", np.int16),
        ("transport_dt_seconds", None, np.float64),
        ("transport_steps", None, np.int32),
        ("transport_simulated_seconds", None, np.float64),
    ):
        if name == "transport_dt_seconds":
            values = [sample["transport"]["dt_s"] for sample in samples]
        elif name == "transport_steps":
            values = [sample["transport"]["steps"] for sample in samples]
        elif name == "transport_simulated_seconds":
            values = [sample["transport"]["simulated_seconds"] for sample in samples]
        else:
            values = [sample[key] for sample in samples]
        arrays[name] = np.array(values, dtype=dtype)
    for name in (
        "counts", "log2_changes", "library_size", "expected_library_size", "rna_integrity",
        "oxygen", "drug", "tumour_fraction", "necrotic_fraction", "hypoxia", "dominant_compartment",
    ):
        arrays[name] = np.array([sample[name] for sample in samples])
    return arrays


def save_patient(samples: list[dict], path: Path, artifact_root: Path) -> list[dict]:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite existing spatial artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    try:
        np.savez_compressed(temporary, **pack_samples(samples))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    digest, relative = _sha256(path), path.relative_to(artifact_root).as_posix()
    return [{
        "sample_id": sample["sample_id"], "specimen_id": sample["specimen_id"],
        "patient": sample["patient"], "timestamp_index": sample["timestamp_index"],
        "timestamp": sample["timestamp"], "artifact": relative,
        "sha256": digest, "spots": int(sample["counts"].shape[0]),
        "genes": len(sample["genes"]), "mri_volume_sha256": sample["volume_sha256"],
        "mri_mask_sha256": sample["mask_sha256"], "mri_status": sample["mri"]["status"],
        "mri_subtype": sample["mri"]["subtype"],
        "observed": False, "clinical_release": False,
    } for sample in samples]


def _patient_path(patient: str, output_dir: Path) -> Path:
    path = output_dir / "samples" / (_identifier(patient, "spatial patient") + ".npz")
    if not path.is_file():
        raise ValueError("spatial patient not found")
    return path


def read_sample(patient: str, timestamp_index: int, output_dir: Path = OUT) -> dict:
    """Read exactly one timestamp for API/frontend consumption without pickle."""
    if isinstance(timestamp_index, bool) or not isinstance(timestamp_index, int) or not 0 <= timestamp_index <= 10000:
        raise ValueError("invalid timestamp index")
    with np.load(_patient_path(patient, output_dir), allow_pickle=False) as data:
        matches = np.flatnonzero(data["timestamp_indices"] == timestamp_index)
        if len(matches) != 1:
            raise ValueError("spatial timestamp not found")
        index = int(matches[0])
        spots = []
        for spot_index in range(len(data["voxel_zyx"])):
            spots.append({
                "voxel_zyx": data["voxel_zyx"][spot_index].tolist(),
                "coordinates_um": data["coordinates_um"][spot_index].tolist(),
                "counts": data["counts"][index, spot_index].tolist(),
                "oxygen": float(data["oxygen"][index, spot_index]),
                "drug": float(data["drug"][index, spot_index]),
                "tumour_fraction": float(data["tumour_fraction"][index, spot_index]),
                "necrotic_fraction": float(data["necrotic_fraction"][index, spot_index]),
                "hypoxia": float(data["hypoxia"][index, spot_index]),
                "dominant_compartment": str(data["dominant_compartment"][index, spot_index]),
            })
        return {
            "schema": str(data["schema"]), "patient": str(data["patient_id"]),
            "sample_id": str(data["sample_ids"][index]),
            "specimen_id": str(data["specimen_ids"][index]),
            "timestamp_index": timestamp_index, "timestamp": str(data["timestamps"][index]),
            "genes": data["genes"].tolist(), "spots": spots,
            "mri": {
                "imaging_study_id": str(data["mri_imaging_study_ids"][index]),
                "volume_path": str(data["mri_volume_paths"][index]),
                "mask_path": str(data["mri_mask_paths"][index]),
                "volume_sha256": str(data["mri_volume_sha256"][index]),
                "mask_sha256": str(data["mri_mask_sha256"][index]),
                "status": str(data["mri_statuses"][index]),
                "subtype": str(data["mri_subtypes"][index]),
                "shape": data["mri_shape"].tolist(), "patient_anatomy": False,
            },
            "drug_exposed": bool(data["drug_exposed"][index]),
            "evidence_audit": json.loads(str(data["evidence_audit_json"][index])),
            "observed": False, "clinical_release": False,
        }


def materialize(*, cohort_dir: Path = COHORT, project_root: Path = ROOT,
                mri_root: Path = MRI_ROOT, output_dir: Path = OUT,
                patient: str | None = None, timestamp_index: int | None = None,
                expected_patients: int = 128, timestamps_per_case: int = 10,
                transport_steps: int | None = None, spot_stride=(4, 8, 8),
                library_size: int = 1200) -> dict:
    """Materialize only after the entire requested source lineage validates."""
    if timestamp_index is not None and patient is None:
        raise ValueError("a timestamp slice requires a patient")
    if patient is not None:
        _identifier(patient, "patient")
    cohort = load_cohort(cohort_dir, project_root=project_root, mri_root=mri_root,
                         expected_patients=expected_patients, timestamps_per_case=timestamps_per_case)
    cases = [case for case in cohort["cases"] if patient is None or case["case_id"] == patient]
    if not cases:
        raise ValueError("unknown cBioPortal longitudinal patient")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError("output directory must be empty; refusing to mix spatial cohorts")
    output_dir.mkdir(parents=True, exist_ok=True)
    parameters = TransportParameters()
    rows, transport_cache = [], {}
    dna_dir = project_root / "data/synthetic-dna-generation/patients"
    for case in cases:
        samples = build_patient(
            case, parameters=parameters, transport_steps=transport_steps,
            spot_stride=spot_stride, library_size=library_size,
            regulatory_evidence=alpha_genome_evidence(dna_dir, case["case_id"]),
            transport_cache=transport_cache,
        )
        if timestamp_index is not None:
            samples = [sample for sample in samples if sample["timestamp_index"] == timestamp_index]
            if not samples:
                raise ValueError("unknown patient timestamp")
        path = output_dir / "samples" / (case["case_id"] + ".npz")
        rows.extend(save_patient(samples, path, output_dir))
    manifest = {
        "schema": "talos.cbioportal-mechanistic-spatial-cohort.v1",
        "status": "complete_model_generated", "patients": len({row["patient"] for row in rows}),
        "timestamps": len(rows), "linked_original_mri_scans": len(rows),
        "spots": sum(row["spots"] for row in rows), "genes": len(GENE_PANEL),
        "gene_panel": list(GENE_PANEL), "spot_stride_zyx": list(spot_stride),
        "unique_mri_volumes": len({row["mri_volume_sha256"] for row in rows}),
        "shared_synthetic_volume_artifacts": cohort["unique_mri_artifacts"],
        "source_cohort": _relative(cohort_dir, project_root),
        "source_case_sha256": {case["case_id"]: case["source_case_sha256"] for case in cases},
        "source_cohort_modified": False, "source_mri_modified": False,
        "mri_coverage_sha256": cohort["coverage_sha256"],
        "mri_training_manifest_sha256": cohort["mri_training_sha256"],
        "mri_coverage": cohort["coverage"],
        "complete_requested_cohort": patient is None and timestamp_index is None,
        "observed": False, "observed_transcriptomes": 0, "observed_images": 0,
        "clinical_release": False, "synthetic": True,
        "physical_specimens_created": False, "source_facts_interpreted_as_measurements": False,
        "model": model_contract(parameters, library_size=library_size), "files": rows,
    }
    # Read back counts directly from saved arrays rather than claiming effects
    # from discarded in-memory state.
    regulatory = structural = 0
    for row in {row["patient"]: row for row in rows}.values():
        with np.load(output_dir / row["artifact"], allow_pickle=False) as data:
            regulatory += int(data["accepted_regulatory_effects"].sum())
            structural += int(data["accepted_structural_hypotheses"].sum())
    manifest["accepted_regulatory_effects"] = regulatory
    manifest["accepted_structural_hypotheses"] = structural
    _atomic_json(output_dir / "manifest.json", manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, default=COHORT)
    parser.add_argument("--project-root", type=Path, default=ROOT)
    parser.add_argument("--mri-root", type=Path, default=MRI_ROOT)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--patient")
    parser.add_argument("--timestamp-index", type=int)
    parser.add_argument("--expected-patients", type=int, default=128)
    parser.add_argument("--timestamps-per-case", type=int, default=10)
    parser.add_argument("--transport-steps", type=int)
    parser.add_argument("--spot-stride", type=int, nargs=3, default=(4, 8, 8))
    parser.add_argument("--library-size", type=int, default=1200)
    args = parser.parse_args()
    result = materialize(
        cohort_dir=args.cohort, project_root=args.project_root, mri_root=args.mri_root,
        output_dir=args.output, patient=args.patient, timestamp_index=args.timestamp_index,
        expected_patients=args.expected_patients, timestamps_per_case=args.timestamps_per_case,
        transport_steps=args.transport_steps, spot_stride=tuple(args.spot_stride),
        library_size=args.library_size,
    )
    print(json.dumps({key: value for key, value in result.items() if key not in {"files", "model"}},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
