import copy
import hashlib
import json

import pytest

from onkorag.data.spatial_mri.contract import ContractError, sha256_json
from onkorag.evaluation.spatial_protein_claims import (
    CLAIM_DEFINITIONS,
    EXPECTATIONS_SCHEMA,
    build_preparation_registry_from_files,
    validate_patient_evaluation_design,
    verify_preparation_registry,
)

COMMIT = "a" * 40
DATE = "2026-12-14"
Q2_CODES = [
    "completed_acquisition_receipt_missing", "measurement_processing_rights_unresolved",
    "declared_material_context_release_missing", "raw_molecular_replicates_unavailable",
    "molecular_pairing_and_quantitative_qc_unavailable", "biological_repeatability_evidence_unavailable",
]


def q2_fixture():
    return {
        "schema_version": "talos.erbb2-phosphorylation.preparation.v2",
        "configuration_hash": "6" * 64, "status": "software_prepared",
        "scientific_qualification": "unqualified", "real_data_readiness": {"status": "blocked", "ready_for_q2": False},
        "legacy_v1_readiness": {"status": "blocked", "ready_for_q2": False, "semantics_preserved": True},
        "blocker_count": len(Q2_CODES),
        "blockers": [{"code": code, "evidence_references": ["synthetic software fixture"]} for code in Q2_CODES],
        "assay_calibrated_component": False, "eligible_for_activity_fit": False,
        "eligible_for_cell_rate_fit": False, "qualified_activity_and_cell_rate_component": False,
        "patient_genotype_verified": False, "ISPY1_transfer": "prohibited", "clinical_release": False,
        "q2_started": False, "q3_started": False, "source_files_modified": False,
        "protected_inputs_unchanged": True, "historical_protected_inputs_unchanged": True,
        "synthetic_fixture_used_for_real_readiness": False,
        "observation_files_created": [], "populated_measurement_summaries_created": [],
        "observation_contents_parsed": False,
    }


def spatial_fixture():
    return {
        "schema_version": "talos.ispy1-synthetic-spatial.v1", "status": "synthetic_fixture",
        "artifact_id": "synthetic-software-fixture-not-a-measurement", "synthetic": True,
        "observed": False, "observed_transcriptomes": 0, "eligible_for_training": False,
        "clinical_release": False, "accepted_regulatory_effects": 0, "accepted_structural_hypotheses": 0,
        "origins": {
            "mri": "measured", "spatial_transcriptomics": "synthetic", "tumour_mask": "expert_annotation",
            "reference_prior": "reference_transfer",
        },
        "scientific": {"measurement_status": "synthetic_only", "real_matched_holdout": "blocked", "clinical_release": False},
        "assay": {"raw_reads_available": False, "allele_readout": "not_simulated"},
        "eligible_tasks": ["simulation", "software_fixture"],
    }


def write_json(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def source_fixture(tmp_path):
    q2_path = tmp_path / "q2" / "q2-preparation-report.json"
    spatial_path = tmp_path / "spatial" / "manifest.json"
    expectations = {
        "schema_version": EXPECTATIONS_SCHEMA,
        "q2": {"output_directory": q2_path.parent.as_posix(), "sha256": write_json(q2_path, q2_fixture()), "configuration_hash": "6" * 64},
        "spatial": {"path": spatial_path.as_posix(), "sha256": write_json(spatial_path, spatial_fixture()), "artifact_id": "synthetic-software-fixture-not-a-measurement"},
    }
    return q2_path, spatial_path, expectations


def build(tmp_path):
    q2_path, spatial_path, expectations = source_fixture(tmp_path)
    registry = build_preparation_registry_from_files(
        q2_path, spatial_path, expectations, implementation_commit=COMMIT, assessment_date=DATE,
    )
    return registry, q2_path, spatial_path, expectations


def reseal(registry):
    result = copy.deepcopy(registry)
    for claim in result["claims"]:
        claim.pop("claim_sha256", None)
        claim["claim_sha256"] = sha256_json(claim)
    result.pop("registry_sha256", None)
    result["registry_sha256"] = sha256_json(result)
    return result


def claim(registry, claim_id):
    return next(row for row in registry["claims"] if row["claim_id"] == claim_id)


def expected_hashes(registry):
    return {name: source["sha256"] for name, source in registry["source_documents"].items()}


def test_current_preparation_registry_is_blocked_and_round_trips(tmp_path):
    registry, *_ = build(tmp_path)
    assert registry["claim_count"] == len(CLAIM_DEFINITIONS) == 9
    assert {row["claim_id"] for row in registry["claims"]} == set(CLAIM_DEFINITIONS)
    assert all(row["status"] == "blocked" for row in registry["claims"])
    assert all(row["support"]["estimate"] is None for row in registry["claims"])
    assert all(row["clinical_release"] is False for row in registry["claims"])
    encoded = json.dumps(registry, sort_keys=True, separators=(",", ":"))
    restored = verify_preparation_registry(encoded, expected_source_hashes=expected_hashes(registry))
    assert restored == registry


def test_caller_pass_metadata_does_not_create_qualification(tmp_path):
    q2_path, spatial_path, expectations = source_fixture(tmp_path)
    document = q2_fixture()
    document.update({"passed": True, "ready": True, "validation_status": "passed"})
    expectations["q2"]["sha256"] = write_json(q2_path, document)
    registry = build_preparation_registry_from_files(q2_path, spatial_path, expectations, implementation_commit=COMMIT, assessment_date=DATE)
    assert all(row["status"] == "blocked" for row in registry["claims"])
    assert "passed" not in registry


def test_changed_source_bytes_are_stale_even_when_semantics_stay_equal(tmp_path):
    q2_path, spatial_path, expectations = source_fixture(tmp_path)
    q2_path.write_bytes(q2_path.read_bytes() + b"\n")
    with pytest.raises(ContractError, match="source_hash_mismatch"):
        build_preparation_registry_from_files(q2_path, spatial_path, expectations, implementation_commit=COMMIT, assessment_date=DATE)


def test_wrong_output_directory_cannot_select_another_assessment(tmp_path):
    q2_path, spatial_path, expectations = source_fixture(tmp_path)
    expectations["q2"]["output_directory"] = "superseded-draft"
    with pytest.raises(ContractError, match="output_identity_mismatch"):
        build_preparation_registry_from_files(q2_path, spatial_path, expectations, implementation_commit=COMMIT, assessment_date=DATE)


def test_q2_boundary_forgery_rejects_even_with_new_source_hash(tmp_path):
    q2_path, spatial_path, expectations = source_fixture(tmp_path)
    document = q2_fixture()
    document["eligible_for_activity_fit"] = True
    expectations["q2"]["sha256"] = write_json(q2_path, document)
    with pytest.raises(ContractError, match="q2_preparation_boundary_violation"):
        build_preparation_registry_from_files(q2_path, spatial_path, expectations, implementation_commit=COMMIT, assessment_date=DATE)


def test_synthetic_origin_and_training_boundary_cannot_be_overwritten(tmp_path):
    q2_path, spatial_path, expectations = source_fixture(tmp_path)
    document = spatial_fixture()
    document["origins"]["spatial_transcriptomics"] = "measured"
    document["eligible_for_training"] = True
    expectations["spatial"]["sha256"] = write_json(spatial_path, document)
    with pytest.raises(ContractError, match="spatial_fixture_boundary_violation"):
        build_preparation_registry_from_files(q2_path, spatial_path, expectations, implementation_commit=COMMIT, assessment_date=DATE)


def test_resealed_q2_receipt_cannot_promote_mri_patient_claim(tmp_path):
    registry, *_ = build(tmp_path)
    target = claim(registry, "mri_genotype_spatial_prediction")
    target["status"] = "passed"
    target["status_reasons"] = []
    target["receipt_hashes"] = {"q2": registry["source_documents"]["q2_preparation"]["sha256"]}
    target["clinical_release"] = True
    forged = reseal(registry)
    with pytest.raises(ContractError, match="preparation_claim_promotion_rejected"):
        verify_preparation_registry(forged, expected_source_hashes=expected_hashes(registry))


def test_stale_adapter_dependency_rejects_resealed_registry(tmp_path):
    registry, *_ = build(tmp_path)
    registry["adapter_sha256"] = "0" * 64
    forged = reseal(registry)
    with pytest.raises(ContractError, match="stale_adapter_dependency"):
        verify_preparation_registry(forged, expected_source_hashes=expected_hashes(registry))


def test_stale_source_dependency_rejects_resealed_registry(tmp_path):
    registry, *_ = build(tmp_path)
    expected = expected_hashes(registry)
    registry["source_documents"]["q2_preparation"]["sha256"] = "0" * 64
    forged = reseal(registry)
    with pytest.raises(ContractError, match="stale_source_dependency"):
        verify_preparation_registry(forged, expected_source_hashes=expected)


def test_changed_claim_configuration_dependency_rejects_resealed_registry(tmp_path):
    registry, *_ = build(tmp_path)
    claim(registry, "q2_relative_phosphorylation_measurement")["dependency_hashes"]["q2_configuration"] = "0" * 64
    forged = reseal(registry)
    with pytest.raises(ContractError, match="stale_claim_dependency"):
        verify_preparation_registry(forged, expected_source_hashes=expected_hashes(registry))


def test_unavailable_cannot_be_serialized_as_zero_measured_support(tmp_path):
    registry, *_ = build(tmp_path)
    target = claim(registry, "spatial_registered_rna_alt_fraction")
    target["support"].update({"estimate": 0.0, "status": "available", "measured_regions": ["whole_volume"], "unsupported_regions": []})
    forged = reseal(registry)
    with pytest.raises(ContractError, match="support_mask_mismatch"):
        verify_preparation_registry(forged, expected_source_hashes=expected_hashes(registry))


def test_synthetic_origin_cannot_be_lost_in_round_trip(tmp_path):
    registry, *_ = build(tmp_path)
    claim(registry, "spatial_registered_gene_expression")["evidence_origins"]["spatial_transcriptomics"] = "measured"
    forged = reseal(registry)
    with pytest.raises(ContractError, match="origin_mismatch"):
        verify_preparation_registry(forged, expected_source_hashes=expected_hashes(registry))


def test_spatial_origin_fields_cannot_be_dropped_from_resealed_claim(tmp_path):
    registry, *_ = build(tmp_path)
    del claim(registry, "spatial_registered_gene_expression")["evidence_origins"]["reference_prior"]
    forged = reseal(registry)
    with pytest.raises(ContractError, match="origin_mismatch"):
        verify_preparation_registry(forged, expected_source_hashes=expected_hashes(registry))


def test_q2_origin_metadata_cannot_be_changed_in_resealed_claim(tmp_path):
    registry, *_ = build(tmp_path)
    claim(registry, "q2_relative_phosphorylation_measurement")["evidence_origins"]["primary_observations"] = "reference_transfer"
    forged = reseal(registry)
    with pytest.raises(ContractError, match="origin_mismatch"):
        verify_preparation_registry(forged, expected_source_hashes=expected_hashes(registry))


def test_same_patient_visits_and_explicit_duplicates_cannot_cross_splits():
    records = [
        {"record_id": "visit-1", "patient_id": "patient-1"},
        {"record_id": "visit-2", "patient_id": "patient-1"},
        {"record_id": "other", "patient_id": "patient-2"},
    ]
    with pytest.raises(ContractError, match="split_leakage"):
        validate_patient_evaluation_design(
            "conditional_spatial_prediction", records,
            {"visit-1": "train", "visit-2": "test", "other": "test"},
            inference_inputs=["mri", "declared_measured_regions"],
        )
    with pytest.raises(ContractError, match="split_leakage"):
        validate_patient_evaluation_design(
            "conditional_spatial_prediction", records,
            {"visit-1": "train", "visit-2": "train", "other": "test"},
            duplicate_pairs=[("visit-1", "other")], inference_inputs=["mri"],
        )


def test_mri_only_design_rejects_target_conditioning_without_promoting():
    records = [{"record_id": "train", "patient_id": "patient-1"}, {"record_id": "test", "patient_id": "patient-2"}]
    assignments = {"train": "train", "test": "test"}
    with pytest.raises(ContractError, match="target_conditioning_leakage"):
        validate_patient_evaluation_design(
            "mri_genotype_spatial_prediction", records, assignments,
            inference_inputs=["mri", "spatial_transcriptomics"],
        )
    design = validate_patient_evaluation_design(
        "mri_genotype_spatial_prediction", records, assignments,
        inference_inputs=["mri", "established_genotype", "acquisition_metadata"],
    )
    assert design["evaluation_status"] == "design_valid"
    assert design["biological_validation"] == "not_run"
    assert design["clinical_release"] is False


def test_duplicate_json_keys_fail_closed(tmp_path):
    registry, *_ = build(tmp_path)
    encoded = json.dumps(registry)
    duplicate = encoded[:-1] + ',"clinical_release":true}'
    with pytest.raises(ContractError, match="duplicate_json_key"):
        verify_preparation_registry(duplicate, expected_source_hashes=expected_hashes(registry))
