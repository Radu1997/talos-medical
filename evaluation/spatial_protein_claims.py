"""Read-only, fail-closed claim registry for preparation-level evidence.

This adapter verifies source bytes and describes blocked scientific claims. It does
not implement a qualification or promotion path for real measurements/predictions.
"""
from __future__ import annotations

import copy
from datetime import date
import hashlib
import json
from pathlib import Path
import re

from onkorag.data.spatial_mri.contract import ContractError, sha256_json
from onkorag.data.spatial_mri.splits import split_groups, validate_splits

REGISTRY_SCHEMA = "talos.spatial-protein.claim-registry.v1"
EXPECTATIONS_SCHEMA = "talos.spatial-protein.claim-source-expectations.v1"
ADAPTER_SCOPE = "preparation_only_no_scientific_promotion"
SPATIAL_PREDICTION_CLAIMS = {"conditional_spatial_prediction", "mri_genotype_spatial_prediction"}
TARGET_CONDITIONING = {"target_spatial_assay", "spatial_transcriptomics", "rna_alt_fraction"}

# These are declarations for the current preparation adapter, not evidence receipts.
CLAIM_DEFINITIONS = {
    "q2_relative_phosphorylation_measurement": {
        "endpoint": "relative_pHER2_Y1248_over_total_HER2", "units": "assay_relative_ratio",
        "population": "declared_endogenous_mcf10a_erbb2_v777l_and_matched_controls",
        "inference_mode": "molecular_measurement", "upstream_claim_ids": [],
        "allowed_inference_inputs": ["permitted_primary_pY1248_and_total_HER2_observations"],
        "required_receipts": ["q2_acquisition_release", "q2_measurement_qc", "q2_biological_repeatability"],
        "reasons": [],
    },
    "q3_net_growth_rate": {
        "endpoint": "viable_cell_net_growth_rate", "units": "day^-1",
        "population": "declared_mcf10a_clone_context_and_untreated_low_egf_window",
        "inference_mode": "linked_molecular_cellular_measurement", "upstream_claim_ids": ["q2_relative_phosphorylation_measurement"],
        "allowed_inference_inputs": ["qualified_q2_measurements", "linked_viable_counts"],
        "required_receipts": ["q3_count_calibration", "q3_molecular_count_linkage", "q3_biological_replication"],
        "reasons": ["q3_counts_and_linkage_unavailable"],
    },
    "q3_separate_birth_death_rates": {
        "endpoint": "separate_proliferation_and_death_rates", "units": "day^-1",
        "population": "declared_mcf10a_clone_context_and_untreated_low_egf_window",
        "inference_mode": "separate_rate_identification", "upstream_claim_ids": ["q3_net_growth_rate"],
        "allowed_inference_inputs": ["qualified_viable_counts", "independent_death_turnover_assay"],
        "required_receipts": ["q3_net_growth_receipt", "independent_death_turnover_receipt"],
        "reasons": ["independent_death_evidence_unavailable"],
    },
    "spatial_registered_gene_expression": {
        "endpoint": "declared_spatial_gene_expression", "units": "declared_assay_count_or_normalized_unit",
        "population": "declared_donor_specimen_section_and_optional_registered_scan",
        "inference_mode": "registered_measurement", "upstream_claim_ids": [],
        "allowed_inference_inputs": ["permitted_section_st", "histology", "physical_geometry"],
        "required_receipts": ["spatial_release_rights", "assay_content_qc", "physical_support_receipt"],
        "reasons": ["measured_spatial_release_unavailable", "release_rights_and_content_review_incomplete"],
    },
    "spatial_registered_rna_alt_fraction": {
        "endpoint": "rna_alt_fraction", "units": "eligible_alt_molecules_per_eligible_total_molecules",
        "population": "declared_variant_donor_specimen_section_and_registered_scan",
        "inference_mode": "registered_measurement", "upstream_claim_ids": [],
        "allowed_inference_inputs": ["allele_capable_st", "validated_variant", "histology", "registered_mri"],
        "required_receipts": ["allele_molecule_lineage", "independent_registration_qc", "physical_support_receipt"],
        "reasons": ["allele_capable_observations_unavailable", "section_to_mri_registration_unavailable"],
    },
    "spatial_inferred_clone_fraction": {
        "endpoint": "inferred_clone_fraction", "units": "mixture_model_fraction",
        "population": "declared_donor_specimen_section_and_clone_model",
        "inference_mode": "conditional_clone_inference", "upstream_claim_ids": [],
        "allowed_inference_inputs": ["audited_st_allele_counts", "dna_clone_model", "histology"],
        "required_receipts": ["component_release_receipt", "clone_model_validation", "molecule_lineage_receipt"],
        "reasons": ["eligible_clone_inference_release_unavailable"],
    },
    "conditional_spatial_prediction": {
        "endpoint": "held_out_spatial_endpoint_prediction", "units": "declared_target_unit",
        "population": "independent_donor_cohort_in_declared_domain",
        "inference_mode": "conditional_inference", "upstream_claim_ids": ["spatial_registered_rna_alt_fraction"],
        "allowed_inference_inputs": ["declared_measured_regions", "registered_mri", "allowed_context"],
        "required_receipts": ["frozen_patient_splits", "independent_molecular_holdout", "calibration_and_utility_receipt"],
        "reasons": ["eligible_measured_development_and_evaluation_cohort_unavailable"],
    },
    "mri_genotype_spatial_prediction": {
        "endpoint": "mri_conditioned_spatial_endpoint_prediction", "units": "declared_target_unit",
        "population": "independent_donor_cohort_with_established_genotype",
        "inference_mode": "mri_genotype_inference", "upstream_claim_ids": ["spatial_registered_rna_alt_fraction"],
        "allowed_inference_inputs": ["mri", "established_genotype", "acquisition_metadata"],
        "required_receipts": ["verified_patient_genotype", "frozen_patient_splits", "external_acquisition_validation"],
        "reasons": ["matched_measured_cohort_unavailable", "patient_genotype_unverified", "external_validation_unavailable"],
    },
    "teacher_incremental_value": {
        "endpoint": "teacher_incremental_improvement_over_baseline", "units": "declared_metric_difference",
        "population": "qualified_measured_endpoint_and_independent_evaluation_units",
        "inference_mode": "paired_teacher_ablation", "upstream_claim_ids": [],
        "allowed_inference_inputs": ["qualified_endpoint", "permitted_teacher_outputs", "baseline_features"],
        "required_receipts": ["teacher_output_rights", "frozen_ablation_protocol", "independent_holdout_evaluation"],
        "reasons": ["qualified_measured_endpoint_unavailable", "teacher_rights_unresolved", "independent_evaluation_cohort_unavailable"],
    },
}


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise ContractError("invalid_source_hash")
    return value.lower()


def _without_hash(record, field):
    return {key: value for key, value in record.items() if key != field}


def _seal(record, field):
    result = copy.deepcopy(record)
    result.pop(field, None)
    result[field] = sha256_json(result)
    return result


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate_json_key", key)
        result[key] = value
    return result


def _read_verified_json(path, expected_sha256, label):
    path = Path(path)
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != _digest(expected_sha256):
        raise ContractError("source_hash_mismatch", label)
    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ContractError("invalid_source_json", label) from error
    if not isinstance(document, dict):
        raise ContractError("invalid_source_document", label)
    return document, actual


def adapter_sha256():
    """Hash the executing adapter so an old registry cannot silently resume."""
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _check_q2_preparation(report, expected):
    expected_flags = {
        "assay_calibrated_component": False, "eligible_for_activity_fit": False,
        "eligible_for_cell_rate_fit": False, "qualified_activity_and_cell_rate_component": False,
        "patient_genotype_verified": False, "ISPY1_transfer": "prohibited",
        "clinical_release": False, "q2_started": False, "q3_started": False,
        "scientific_qualification": "unqualified", "status": "software_prepared",
        "source_files_modified": False, "protected_inputs_unchanged": True,
        "historical_protected_inputs_unchanged": True,
        "synthetic_fixture_used_for_real_readiness": False,
    }
    if any(report.get(field) != value for field, value in expected_flags.items()):
        raise ContractError("q2_preparation_boundary_violation")
    readiness = report.get("real_data_readiness")
    if (not isinstance(readiness, dict) or readiness.get("status") != "blocked"
            or readiness.get("ready_for_q2") is not False):
        raise ContractError("q2_preparation_boundary_violation")
    legacy = report.get("legacy_v1_readiness")
    if (not isinstance(legacy, dict) or legacy.get("status") != "blocked"
            or legacy.get("ready_for_q2") is not False or legacy.get("semantics_preserved") is not True):
        raise ContractError("legacy_v1_boundary_violation")
    if (report.get("observation_files_created") != []
            or report.get("populated_measurement_summaries_created") != []
            or report.get("observation_contents_parsed") is not False):
        raise ContractError("unexpected_q2_observations")
    if report.get("configuration_hash") != _digest(expected["configuration_hash"]):
        raise ContractError("configuration_identity_mismatch")
    blockers = report.get("blockers")
    if (not isinstance(blockers, list) or not blockers
            or report.get("blocker_count") != len(blockers)):
        raise ContractError("q2_blockers_required")
    codes = []
    for blocker in blockers:
        if (not isinstance(blocker, dict) or not isinstance(blocker.get("code"), str)
                or not blocker["code"] or not isinstance(blocker.get("evidence_references"), list)
                or not blocker["evidence_references"]):
            raise ContractError("invalid_q2_blocker")
        codes.append(blocker["code"])
    if len(set(codes)) != len(codes):
        raise ContractError("duplicate_q2_blocker")
    return sorted(codes)


def _check_spatial_fixture(manifest, expected):
    origins = manifest.get("origins")
    scientific = manifest.get("scientific")
    expected_flags = {
        "schema_version": "talos.ispy1-synthetic-spatial.v1", "status": "synthetic_fixture",
        "synthetic": True, "observed": False, "observed_transcriptomes": 0,
        "eligible_for_training": False, "clinical_release": False,
        "accepted_regulatory_effects": 0, "accepted_structural_hypotheses": 0,
    }
    if any(manifest.get(field) != value for field, value in expected_flags.items()):
        raise ContractError("spatial_fixture_boundary_violation")
    if (not isinstance(origins, dict) or origins.get("mri") != "measured"
            or origins.get("spatial_transcriptomics") != "synthetic"
            or origins.get("tumour_mask") != "expert_annotation"):
        raise ContractError("spatial_origin_mismatch")
    if (not isinstance(scientific, dict) or scientific.get("measurement_status") != "synthetic_only"
            or scientific.get("real_matched_holdout") != "blocked"
            or scientific.get("clinical_release") is not False):
        raise ContractError("spatial_scientific_boundary_violation")
    assay = manifest.get("assay")
    if (not isinstance(assay, dict) or assay.get("raw_reads_available") is not False
            or assay.get("allele_readout") != "not_simulated"):
        raise ContractError("unexpected_spatial_allele_evidence")
    if set(manifest.get("eligible_tasks") or []) != {"simulation", "software_fixture"}:
        raise ContractError("spatial_fixture_task_promotion")
    if manifest.get("artifact_id") != expected["artifact_id"]:
        raise ContractError("spatial_artifact_identity_mismatch")
    if not isinstance(manifest.get("artifact_id"), str) or not manifest["artifact_id"]:
        raise ContractError("spatial_artifact_identity_mismatch")
    return copy.deepcopy(origins)


def _claim(claim_id, reasons, origins, sources, code_hash, commit, created, rights_scope):
    definition = CLAIM_DEFINITIONS[claim_id]
    record = {
        "schema_version": REGISTRY_SCHEMA, "claim_id": claim_id, "claim_version": 1,
        "endpoint": definition["endpoint"], "units": definition["units"],
        "population": definition["population"], "material_context": definition["population"],
        "inference_mode": definition["inference_mode"],
        "allowed_inference_inputs": copy.deepcopy(definition["allowed_inference_inputs"]),
        "physical_support": "unavailable", "native_resolution": None,
        "requested_resolution": None, "effective_resolution": None,
        "evidence_origins": copy.deepcopy(origins), "required_receipts": copy.deepcopy(definition["required_receipts"]),
        "receipt_hashes": {}, "dependency_hashes": {
            "q2_preparation_file": sources["q2_preparation"]["sha256"],
            "spatial_manifest_file": sources["spatial_fixture"]["sha256"],
            "q2_configuration": sources["q2_preparation"]["configuration_hash"],
            "adapter": code_hash,
        },
        "status": "blocked", "status_reasons": sorted(set(reasons)),
        "software_status": "prepared" if claim_id.startswith("q2_") else "preparation_only",
        "numerical_status": "not_run_by_this_adapter", "biological_validation": "not_run",
        "rights_scope": rights_scope, "unsupported_claims": ["patient_transfer", "clinical_release"],
        "created_at": created, "implementation_commit": commit,
        "measurement_status": "unavailable", "prediction_status": "not_run",
        "validation_status": "blocked", "clinical_release": False,
        "upstream_claim_ids": copy.deepcopy(definition["upstream_claim_ids"]),
        "support": {
            "status": "unavailable", "estimate": None, "unavailable_reason": sorted(set(reasons))[0],
            "measured_regions": [], "unsupported_regions": ["declared_claim_support"],
            "synthetic_fallback": False,
        },
    }
    return _seal(record, "claim_sha256")


def build_preparation_registry_from_files(q2_path, spatial_path, expectations, *, implementation_commit, assessment_date):
    """Verify source bytes/path identities and emit only blocked preparation claims."""
    if not isinstance(expectations, dict) or expectations.get("schema_version") != EXPECTATIONS_SCHEMA:
        raise ContractError("invalid_source_expectations")
    q2_expected, spatial_expected = expectations.get("q2"), expectations.get("spatial")
    if not isinstance(q2_expected, dict) or not isinstance(spatial_expected, dict):
        raise ContractError("invalid_source_expectations")
    if not isinstance(implementation_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", implementation_commit):
        raise ContractError("invalid_implementation_commit")
    try:
        created = date.fromisoformat(assessment_date).isoformat()
    except (TypeError, ValueError) as error:
        raise ContractError("invalid_assessment_date") from error
    q2_path, spatial_path = Path(q2_path), Path(spatial_path)
    if q2_path.name != "q2-preparation-report.json":
        raise ContractError("output_identity_mismatch")
    output_directory = q2_path.parent.as_posix()
    if output_directory != Path(q2_expected.get("output_directory", "")).as_posix():
        raise ContractError("output_identity_mismatch")
    if spatial_path.as_posix() != Path(spatial_expected.get("path", "")).as_posix():
        raise ContractError("spatial_output_identity_mismatch")
    q2, q2_hash = _read_verified_json(q2_path, q2_expected.get("sha256"), "q2_preparation")
    spatial, spatial_hash = _read_verified_json(spatial_path, spatial_expected.get("sha256"), "spatial_fixture")
    q2_reasons = _check_q2_preparation(q2, q2_expected)
    origins = _check_spatial_fixture(spatial, spatial_expected)
    sources = {
        "q2_preparation": {
            "path": q2_path.as_posix(), "sha256": q2_hash,
            "configuration_hash": q2["configuration_hash"], "output_directory": output_directory,
            "byte_verified": True,
        },
        "spatial_fixture": {
            "path": spatial_path.as_posix(), "sha256": spatial_hash,
            "artifact_id": spatial["artifact_id"], "origins": copy.deepcopy(origins), "byte_verified": True,
        },
    }
    code_hash = adapter_sha256()
    claims = []
    for claim_id in sorted(CLAIM_DEFINITIONS):
        if claim_id == "q2_relative_phosphorylation_measurement":
            reasons, claim_origins, rights = q2_reasons, {"publication_metadata": "reference_transfer", "primary_observations": "unavailable"}, "acquisition_processing_rights_unresolved"
        elif claim_id.startswith("spatial_"):
            reasons, claim_origins, rights = CLAIM_DEFINITIONS[claim_id]["reasons"], origins, "component_rights_require_release_review"
        elif claim_id == "teacher_incremental_value":
            reasons, claim_origins, rights = CLAIM_DEFINITIONS[claim_id]["reasons"], {}, "teacher_output_rights_unresolved"
        else:
            reasons, claim_origins, rights = CLAIM_DEFINITIONS[claim_id]["reasons"], {}, "not_established_for_scientific_claim"
        claims.append(_claim(claim_id, reasons, claim_origins, sources, code_hash, implementation_commit, created, rights))
    registry = {
        "schema_version": REGISTRY_SCHEMA, "adapter_scope": ADAPTER_SCOPE,
        "registry_id": "preparation-" + sha256_json({"sources": sources, "created": created, "adapter": code_hash})[:16],
        "created_at": created, "implementation_commit": implementation_commit,
        "adapter_sha256": code_hash, "source_documents": sources,
        "claims": claims, "claim_count": len(claims), "clinical_release": False,
    }
    return _seal(registry, "registry_sha256")


def verify_preparation_registry(payload, *, expected_source_hashes=None, expected_adapter_sha256=None):
    """Verify hashes and preparation semantics, including a re-sealed forged payload."""
    if isinstance(payload, (str, bytes, bytearray)):
        try:
            payload = json.loads(payload, object_pairs_hook=_no_duplicate_keys)
        except json.JSONDecodeError as error:
            raise ContractError("invalid_registry_json") from error
    if not isinstance(payload, dict) or payload.get("schema_version") != REGISTRY_SCHEMA:
        raise ContractError("invalid_registry_schema")
    if (payload.get("adapter_scope") != ADAPTER_SCOPE or payload.get("clinical_release") is not False
            or payload.get("claim_count") != len(CLAIM_DEFINITIONS)):
        raise ContractError("registry_boundary_violation")
    if payload.get("registry_sha256") != sha256_json(_without_hash(payload, "registry_sha256")):
        raise ContractError("registry_hash_mismatch")
    current_code = adapter_sha256() if expected_adapter_sha256 is None else _digest(expected_adapter_sha256)
    if payload.get("adapter_sha256") != current_code:
        raise ContractError("stale_adapter_dependency")
    if not isinstance(payload.get("implementation_commit"), str) or not re.fullmatch(r"[0-9a-f]{40}", payload["implementation_commit"]):
        raise ContractError("invalid_implementation_commit")
    try:
        created = date.fromisoformat(payload.get("created_at")).isoformat()
    except (TypeError, ValueError) as error:
        raise ContractError("invalid_assessment_date") from error
    if expected_source_hashes is not None and not isinstance(expected_source_hashes, dict):
        raise ContractError("invalid_source_expectations")
    sources = payload.get("source_documents")
    if not isinstance(sources, dict) or set(sources) != {"q2_preparation", "spatial_fixture"}:
        raise ContractError("source_dependency_mismatch")
    for name, source in sources.items():
        if (not isinstance(source, dict) or source.get("byte_verified") is not True
                or not isinstance(source.get("path"), str) or not source["path"]):
            raise ContractError("source_dependency_mismatch")
        _digest(source.get("sha256"))
        if expected_source_hashes is not None and source["sha256"] != _digest(expected_source_hashes.get(name)):
            raise ContractError("stale_source_dependency", name)
    q2_source = sources["q2_preparation"]
    spatial_source = sources["spatial_fixture"]
    _digest(q2_source.get("configuration_hash"))
    if (q2_source["path"] != Path(q2_source.get("output_directory", "")).joinpath("q2-preparation-report.json").as_posix()
            or not isinstance(spatial_source.get("artifact_id"), str)
            or not spatial_source["artifact_id"]):
        raise ContractError("output_identity_mismatch")
    source_origins = spatial_source.get("origins")
    required_spatial_origins = {
        "mri": "measured", "spatial_transcriptomics": "synthetic", "tumour_mask": "expert_annotation",
    }
    if (not isinstance(source_origins, dict)
            or any(source_origins.get(field) != origin for field, origin in required_spatial_origins.items())):
        raise ContractError("origin_mismatch", "spatial_fixture")
    expected_registry_id = "preparation-" + sha256_json({"sources": sources, "created": created, "adapter": current_code})[:16]
    if payload.get("registry_id") != expected_registry_id:
        raise ContractError("registry_identity_mismatch")
    claims = payload.get("claims")
    if not isinstance(claims, list) or len(claims) != len(CLAIM_DEFINITIONS):
        raise ContractError("claim_set_mismatch")
    seen = set()
    for claim in claims:
        if not isinstance(claim, dict) or claim.get("claim_id") not in CLAIM_DEFINITIONS:
            raise ContractError("unknown_claim")
        claim_id = claim["claim_id"]
        if claim_id in seen:
            raise ContractError("duplicate_claim")
        seen.add(claim_id)
        definition = CLAIM_DEFINITIONS[claim_id]
        if (claim.get("claim_sha256") != sha256_json(_without_hash(claim, "claim_sha256"))
                or claim.get("schema_version") != REGISTRY_SCHEMA
                or claim.get("claim_version") != 1
                or claim.get("endpoint") != definition["endpoint"] or claim.get("units") != definition["units"]):
            raise ContractError("claim_hash_or_identity_mismatch", claim_id)
        if claim.get("created_at") != created or claim.get("implementation_commit") != payload["implementation_commit"]:
            raise ContractError("claim_assessment_identity_mismatch", claim_id)
        if (claim.get("status") != "blocked" or not isinstance(claim.get("status_reasons"), list)
                or not claim["status_reasons"] or claim.get("clinical_release") is not False
                or claim.get("receipt_hashes") != {} or claim.get("biological_validation") != "not_run"
                or claim.get("measurement_status") != "unavailable" or claim.get("validation_status") != "blocked"):
            raise ContractError("preparation_claim_promotion_rejected", claim_id)
        if (claim.get("required_receipts") != definition["required_receipts"]
                or claim.get("allowed_inference_inputs") != definition["allowed_inference_inputs"]
                or claim.get("upstream_claim_ids") != definition["upstream_claim_ids"]):
            raise ContractError("claim_contract_mismatch", claim_id)
        support = claim.get("support")
        if (not isinstance(support, dict) or support.get("status") != "unavailable"
                or support.get("estimate") is not None or support.get("measured_regions") != []
                or not support.get("unsupported_regions") or support.get("synthetic_fallback") is not False
                or support.get("unavailable_reason") not in claim["status_reasons"]):
            raise ContractError("support_mask_mismatch", claim_id)
        origins = claim.get("evidence_origins")
        if claim_id == "q2_relative_phosphorylation_measurement":
            expected_origins = {"publication_metadata": "reference_transfer", "primary_observations": "unavailable"}
        elif claim_id.startswith("spatial_"):
            expected_origins = source_origins
        else:
            expected_origins = {}
        if not isinstance(origins, dict) or origins != expected_origins:
            raise ContractError("origin_mismatch", claim_id)
        dependencies = claim.get("dependency_hashes")
        expected_dependencies = {
            "q2_preparation_file": sources["q2_preparation"]["sha256"],
            "spatial_manifest_file": sources["spatial_fixture"]["sha256"],
            "q2_configuration": sources["q2_preparation"].get("configuration_hash"),
            "adapter": current_code,
        }
        if dependencies != expected_dependencies:
            raise ContractError("stale_claim_dependency", claim_id)
    if seen != set(CLAIM_DEFINITIONS):
        raise ContractError("claim_set_mismatch")
    return copy.deepcopy(payload)


def validate_patient_evaluation_design(claim_id, records, assignments, *, duplicate_pairs=(), inference_inputs=()):
    """Reuse patient/donor split checks; a valid design is not a biological pass."""
    if claim_id not in SPATIAL_PREDICTION_CLAIMS:
        raise ContractError("unsupported_patient_evaluation_claim")
    if (not isinstance(inference_inputs, (list, tuple)) or not inference_inputs
            or not all(isinstance(value, str) and value for value in inference_inputs)):
        raise ContractError("invalid_inference_inputs")
    if claim_id == "mri_genotype_spatial_prediction" and set(inference_inputs) & TARGET_CONDITIONING:
        raise ContractError("target_conditioning_leakage")
    splits = validate_splits(records, assignments, groups=split_groups(records, duplicate_pairs))
    result = {
        "schema_version": "talos.spatial-protein.patient-evaluation-design.v1",
        "claim_id": claim_id, "split_receipt": splits,
        "inference_inputs": sorted(set(inference_inputs)),
        "evaluation_status": "design_valid", "biological_validation": "not_run", "clinical_release": False,
    }
    return _seal(result, "evaluation_design_sha256")
