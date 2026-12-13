"""Offline spatial-MRI workflow, provenance export and scientific mode gates.

Only the explicit synthetic vertical fixture is executable without a matched
cohort. Real modes fail closed and never silently substitute that fixture.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from onkorag.data.spatial_mri.contract import (
    ContractError, evaluate_eligibility, freeze_manifest, sha256_json,
)
from onkorag.imaging.spatial_mri_registration import display_contract, make_transform
from onkorag.model.spatial_alleles import fraction_posterior, project_allele_posterior
from onkorag.model.spatial_mri_model import freeze_model_config, map_artifact, mode_gate

WORKFLOW_SCHEMA = "talos.spatial-mri.workflow.v1"
FIXTURE_TIME = "2026-12-13T00:00:00Z"


def json_ready(value):
    """Convert arrays/scalars and nonfinite values to strict JSON nulls."""
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_ready(item) for item in value]
    if isinstance(value, np.ndarray):
        return json_ready(value.tolist())
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    raise ContractError("non_serializable_artifact", type(value).__name__)


def seal_artifact(artifact):
    result = json_ready(copy.deepcopy(artifact))
    result.pop("artifact_sha256", None)
    if result.get("clinical_release") is not False:
        raise ContractError("clinical_release_forbidden")
    result["artifact_sha256"] = sha256_json(result)
    return result


def verify_artifact(artifact):
    if not isinstance(artifact, dict) or artifact.get("clinical_release") is not False:
        raise ContractError("invalid_artifact")
    digest = artifact.get("artifact_sha256")
    if not isinstance(digest, str) or digest != sha256_json({key: value for key, value in artifact.items()
                                                              if key != "artifact_sha256"}):
        raise ContractError("artifact_hash_mismatch")
    return artifact


def export_artifact(path, artifact):
    """Atomically export once; an identical completed result is safely resumable."""
    path = Path(path)
    sealed = seal_artifact(artifact)
    encoded = json.dumps(sealed, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if path.exists():
        existing = verify_artifact(json.loads(path.read_text(encoding="utf-8")))
        if existing != sealed:
            raise ContractError("artifact_already_exists")
        return {"status": "resumed", "artifact": existing, "path": str(path)}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary.write_text(encoded, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return {"status": "completed", "artifact": sealed, "path": str(path)}


def reimport_artifact(path):
    artifact = json.loads(Path(path).read_text(encoding="utf-8"))
    return verify_artifact(artifact)


def dependency_receipt(dependencies):
    if not isinstance(dependencies, dict) or not dependencies:
        raise ContractError("missing_dependency_hashes")
    for name, digest in dependencies.items():
        if not isinstance(name, str) or not isinstance(digest, str) or len(digest) != 64:
            raise ContractError("invalid_dependency_hash", name)
        try:
            bytes.fromhex(digest)
        except ValueError as error:
            raise ContractError("invalid_dependency_hash", name) from error
    return {"dependency_hashes": dict(sorted(dependencies.items())),
            "dependency_receipt_sha256": sha256_json(dependencies)}


def dependency_is_current(artifact, dependencies):
    expected = dependency_receipt(dependencies)["dependency_receipt_sha256"]
    return artifact.get("dependency_receipt_sha256") == expected


def real_data_mode(link, assay, *, mode="registered_measurement", qualified_model=None,
                   scientific_decision=None, acquisition_supported=False):
    """Return typed unavailable real-data states without synthetic fallback."""
    if mode == "mri_genotype_inference":
        origins = link.get("origins", {})
        reasons = []
        if origins.get("mri") != "measured" or origins.get("variant") != "measured":
            reasons.append("provenance_mismatch")
        if link.get("same_patient") is not True or link.get("rights_established") is not True:
            reasons.append("patient_or_rights_not_established")
        if (link.get("target_st_available") is True
                or {"target_spatial_assay", "rna_alt_fraction"} & set(link.get("inference_inputs", []))):
            reasons.append("target_conditioning_leakage")
        decision = mode_gate(mode, qualified_model=qualified_model, scientific_decision=scientific_decision,
                             acquisition_supported=acquisition_supported)
        if not decision.get("enabled"):
            reasons.append(decision["reason"])
        if reasons:
            return {"schema_version": WORKFLOW_SCHEMA, "status": "unavailable", "mode": mode,
                    "measurement_status": "unavailable", "prediction_status": "not_run",
                    "validation_status": "blocked", "reasons": list(dict.fromkeys(reasons)),
                    "estimate": None, "synthetic_fallback": False, "clinical_release": False}
        return {"schema_version": WORKFLOW_SCHEMA, "status": "qualified_model_required_for_execution",
                "mode": mode, "decision": decision, "clinical_release": False}
    eligibility = evaluate_eligibility(link, assay, task=mode)
    if not eligibility["eligible_tasks"]:
        return {
            "schema_version": WORKFLOW_SCHEMA, "status": "unavailable", "mode": mode,
            "measurement_status": "unavailable", "prediction_status": "not_run",
            "validation_status": "blocked", "reasons": eligibility["reasons"],
            "estimate": None, "synthetic_fallback": False, "atlas_fallback": False,
            "clinical_release": False,
        }
    if mode == "registered_measurement":
        return {
            "schema_version": WORKFLOW_SCHEMA, "status": "measurement_candidate", "mode": mode,
            "measurement_status": "available", "prediction_status": "not_applicable",
            "validation_status": "not_run", "independent_registration_pass": False,
            "independent_molecular_pass": False, "reasons": ["independent_regional_validation_required"],
            "synthetic_fallback": False, "clinical_release": False,
        }
    decision = mode_gate(mode, qualified_model=qualified_model, scientific_decision=scientific_decision,
                         acquisition_supported=acquisition_supported)
    if not decision["enabled"]:
        return {
            "schema_version": WORKFLOW_SCHEMA, "status": "unavailable", "mode": mode,
            "measurement_status": "available" if mode == "conditional_inference" else "unavailable",
            "prediction_status": "not_run", "validation_status": "blocked",
            "reasons": [decision["reason"]], "estimate": None,
            "synthetic_fallback": False, "clinical_release": False,
        }
    return {"schema_version": WORKFLOW_SCHEMA, "status": "qualified_model_required_for_execution",
            "mode": mode, "decision": decision, "clinical_release": False}


def synthetic_vertical_fixture(*, draws=4000, seed=20261213):
    """One conspicuous synthetic section, not a real patient or 3D measurement."""
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 100:
        raise ContractError("invalid_posterior_draw_count")
    link = {
        "patient_id": "synthetic-patient-fixture", "lesion_id": "synthetic-lesion-fixture",
        "specimen_id": "synthetic-section-fixture", "series_id": "synthetic-mri-fixture",
        "same_patient": True, "same_lesion": True, "same_specimen": True,
        "side_match": True, "temporal_compatibility": True, "registered": True,
        "rights_established": True, "origins": {"mri": "synthetic", "spatial_assay": "synthetic",
                                                 "variant": "synthetic"},
        "evidence_pointers": {"fixture": "spatial-mri/offline-fixture-v1"},
    }
    assay = {
        "origin": "synthetic", "gene_counts": {"ERBB2": 102}, "count_units": "synthetic_umi",
        "gene_axis": "fixture-genes-v1", "count_provenance": "offline_fixture_counts",
        "allele_readout": "raw_reads", "raw_reads_available": True, "barcodes_available": True,
        "transcript_capture": True, "allele_mapping_qc": True,
    }
    eligibility = evaluate_eligibility(link, assay, task="simulation")
    if not eligibility["eligible_tasks"]:
        raise ContractError("invalid_synthetic_fixture", ",".join(eligibility["reasons"]))
    observations = [fraction_posterior(1, 1, evidence_class="synthetic"),
                    fraction_posterior(90, 10, evidence_class="synthetic")]
    transform = make_transform(np.eye(4), source_frame="LPS", target_frame="LPS",
                               transform_id="synthetic-section-to-mri-fixture")
    projection = project_allele_posterior(observations, [[1.0, 0.0], [1.0, 0.0]], draws=draws, seed=seed)
    config = freeze_model_config({"model_id": "offline-count-projection-fixture-v1", "mode": "simulation",
                                  "patient_split_sha256": "0" * 64, "allowed_inputs": ["synthetic_counts"],
                                  "seed": seed, "calibration": "analytic_beta_posterior"})
    source_manifest = freeze_manifest({"source_ids": ["synthetic-mri-fixture", "synthetic-section-fixture"],
                                       "origin": "synthetic", "eligible_real_training": False})
    coverage = (1 - projection["uncovered_support"]).tolist()
    map_record = map_artifact(
        estimate=projection["estimate"], interval=projection["credible_interval"],
        support=projection["available"], coverage=coverage, evidence_class="synthetic", mode="simulation",
        variant_id="synthetic-variant-1", frame="LPS", effective_resolution_mm=[2, 2, 2],
        interval_target="latent_allele_fraction", affine=np.eye(4).tolist(),
        input_hashes={"transform": transform["affine_sha256"], "config": config["config_sha256"],
                      "source_manifest": source_manifest["manifest_sha256"]},
        native_support="two_synthetic_spots_one_section",
    )
    map_record["unavailable_reasons"] = [None, "unsupported_3d_extent"]
    map_record["synthetic_display_label"] = "SYNTHETIC — NOT A PATIENT MEASUREMENT"
    map_record = seal_artifact(map_record)
    dependencies = dependency_receipt({"source_manifest": source_manifest["manifest_sha256"],
                                       "transform": transform["affine_sha256"], "config": config["config_sha256"]})
    artifact = {
        "schema_version": WORKFLOW_SCHEMA, "artifact_id": "spatial-mri-synthetic-vertical-v1",
        "created_at": FIXTURE_TIME, "producing_code_commit": "e63d6dc5d1ad53052f1740acfd4dd0e1caf8169f",
        "working_tree_implementation": True, "config": config, "seed": seed,
        "numerical_precision": "float64", "environment": {"numpy": np.__version__},
        "identifiers": link, "eligibility": eligibility, "assay_origin": "synthetic",
        "observations": observations, "transform": transform, "source_manifest": source_manifest,
        "projection": projection, "map": map_record, **dependencies,
        "geometry_extent": "single_section_no_measured_3d_extent",
        "scientific": {"shared_generator_synthetic": "numerical_fixture_only",
                       "different_generator_synthetic": "not_run", "real_matched_holdout": "blocked",
                       "G0_identity_and_rights": "blocked", "G1_spatial_measurement": "blocked",
                       "G2_numerical_validity": "fixture_only", "G3_learned_utility": "not_run",
                       "G4_regional_scientific_validity": "blocked", "biological_validation": "not_run"},
        "resource_use": {"paid_api_calls": 0, "remote_gpu_jobs": 0, "training_jobs": 0},
        "clinical_release": False,
    }
    return seal_artifact(artifact)


def render_map(map_record, display_pixels):
    """Keep data/support/interval hashes unchanged at every display size."""
    verify_artifact(map_record)
    return display_contract(map_record, display_pixels)


def offline_resource_plan():
    return {
        "execution_authorized": False, "eligible_real_pairs": 0,
        "paid_api_calls": 0, "remote_gpu_jobs": 0, "training_jobs": 0,
        "large_downloads": 0, "folding_jobs": 0,
        "remaining_dependency_owners": {
            "data": "matched specimen identity, rights and allele-capable assays",
            "registration": "independent physical landmarks at the requested reporting scale",
            "molecular": "independent regional RNA measurements and assay repeatability",
            "physics": "acquisition-matched phantom and held-out quantitative scans",
            "teachers": "artifact-specific training rights and independent molecular utility",
            "validation": "frozen patient-held-out external evaluation",
        },
        "clinical_release": False,
    }


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
