"""Metadata-only synthetic contract tests for acquisition receipt validation."""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import validate_acquisition_receipt as receipt_validator


WORKSPACE = Path(__file__).resolve().parents[3]
ASSAY_DIRECTORY = Path(__file__).resolve().parent
TEMPLATE_PATH = ASSAY_DIRECTORY / "acquisition-receipt-template.json"
SPECIFICATION_PATH = ASSAY_DIRECTORY / "acquisition-specification.md"
TEMP_PARENT = WORKSPACE / "experiments" / "protein-tissue-assays"
TIMES = (24, 72, 120, 168)
ROLES = ("v777l_target", "targeted_wt_control")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class AcquisitionReceiptContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory(
            prefix="receipt-contract-", dir=TEMP_PARENT
        )
        self.release = Path(self.temporary_directory.name).resolve()
        (self.release / "sources").mkdir()
        self.source_path = self.release / "sources" / "metadata.txt"
        self.source_path.write_bytes(
            b"Synthetic metadata-only validator contract fixture; no observations.\n"
        )
        self.source_sha256 = sha256(self.source_path)
        self.receipt_path = self.release / "acquisition-receipt.json"
        with TEMPLATE_PATH.open("r", encoding="utf-8") as handle:
            self.template = json.load(handle)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def context(self, role: str) -> dict:
        short = "target" if role == "v777l_target" else "control"
        return {
            "cell_context_id": f"context-{short}",
            "context_role": role,
            "reported_label": "MCF-10A ERBB2 V777L" if short == "target" else "MCF-10A targeted WT",
            "parental_line": "MCF-10A",
            "supplier": "Synthetic fixture supplier",
            "derivation_laboratory": "Synthetic fixture laboratory",
            "targeting_campaign": "matched-campaign-1",
            "clone_id": f"clone-{short}",
            "clone_to_assay_mapping": f"clone-{short} maps only to context-{short}",
            "independent_culture_ids": [f"culture-{short}-{batch}" for batch in range(1, 4)],
            "parental_str_evidence": "Matched parental STR declaration",
            "derivative_str_evidence": "Matched derivative STR declaration",
            "mycoplasma_method": "PCR",
            "mycoplasma_test_date": "2026-01-01",
            "mycoplasma_result": "negative",
            "transcript_accession_version": "NM_004448.4",
            "protein_accession_version": "NP_004439.2",
            "complete_assayed_sequence_source_id": "source-metadata",
            "complete_assayed_sequence_sha256": self.source_sha256,
            "sequence_length": 1255,
            "full_variant_list": (
                ["ERBB2 c.2329G>T (V777L)"]
                if short == "target"
                else ["No ERBB2 variants detected in the complete assayed sequence"]
            ),
            "full_haplotype": "V777L/WT" if short == "target" else "WT/WT",
            "phasing_status": "phased",
            "phasing_limitations": "None in this synthetic metadata contract",
            "zygosity": "heterozygous" if short == "target" else "wild-type",
            "engineering_method": "Endogenous knock-in" if short == "target" else "Matched targeting control",
            "targeting_vector": "campaign-1-vector",
            "targeted_locus": "ERBB2 exon 20",
            "selection_cassette_history": "Cre removed",
            "exact_post_cre_residual_sequence": "Declared residual sequence",
            "expression_vector": "none_endogenous",
            "expression_context": "endogenous_not_cdna_overexpression",
            "transgene_or_copy_state": "Endogenous; no transgene",
            "tags_or_truncations": "None",
            "engineered_or_off_target_edits": [],
            "PIK3CA_allele_state": "wild-type; no engineered E545K",
            "other_background_alterations": [],
            "complete_background_status": "complete",
            "erbb2_amplification_or_copy_measurement": "Diploid declaration",
            "total_her2_measurement": "Linked total HER2 metadata",
            "surface_her2_measurement": "Linked surface HER2 metadata",
            "maintenance_medium": "Recorded separately",
            "assay_medium_base": "DMEM/F12 1:1",
            "assay_serum": "1% charcoal/dextran-stripped FBS",
            "egf_value": 0.2,
            "egf_units": "ng/mL",
            "insulin_concentration": "Recorded",
            "hydrocortisone_concentration": "Recorded",
            "cholera_toxin_concentration": "Recorded",
            "other_supplements": "None",
            "culture_dimension": "2D",
            "matrix_or_coating": "None",
            "treatment": "untreated",
            "passage_number": 10,
            "confluence": "Recorded",
            "oxygen_or_hypoxia": "Normoxia",
            "temperature": "37 C",
            "co2": "5%",
            "medium_change_schedule": "Every third day",
            "pre_assay_treatment_or_synchronization": "None",
            "unmeasured_fields": [],
            "exact_identity_status": "passed",
            "culture_context_status": "passed",
            "clinical_release": False,
        }

    def sister_groups(self) -> list[dict]:
        groups = []
        for batch in range(1, 4):
            for time in TIMES:
                for role in ROLES:
                    short = "target" if role == "v777l_target" else "control"
                    groups.append(
                        {
                            "sister_well_group_id": f"sister-{batch}-{time}-{short}",
                            "cell_context_id": f"context-{short}",
                            "clone_id": f"clone-{short}",
                            "biological_batch_id": f"batch-{batch}",
                            "biological_replicate_id": f"biological-replicate-{batch}",
                            "independent_culture_id": f"culture-{short}-{batch}",
                            "control_group_id": f"matched-{batch}-{time}",
                            "time_hours": time,
                            "time_zero_definition": "Measured post-seeding baseline",
                            "plate_ids": [f"plate-{batch}-{time}-{short}"],
                            "molecular_lysate_well_ids": [f"lysate-{batch}-{time}-{short}"],
                            "viable_count_well_ids": [f"count-{batch}-{time}-{short}"],
                            "death_assay_well_ids": [],
                            "technical_replicate_ids": [f"technical-{batch}-{time}-{short}-1", f"technical-{batch}-{time}-{short}-2"],
                            "technical_wells_nested": True,
                            "randomized_well_layout_source_id": "source-metadata",
                            "shared_culture_and_condition_verified": True,
                            "exclusions": [],
                        }
                    )
        return groups

    def antibody(self, identifier: str, target: str, phosphosite: str) -> dict:
        return {
            "antibody_id": identifier,
            "target": target,
            "phosphosite": phosphosite,
            "supplier": "Synthetic supplier",
            "catalog": f"catalog-{identifier}",
            "host": "rabbit",
            "lot": f"lot-{identifier}",
            "dilution": "1:1000",
            "validation_evidence_source_id": "source-metadata",
        }

    def rights_record(self, artifact_class: str) -> dict:
        return {
            "rights_receipt_id": f"rights-{artifact_class}",
            "artifact_class": artifact_class,
            "source_ids": ["source-metadata"],
            "terms_document_source_ids": ["source-metadata"],
            "storage": "permitted",
            "processing": "permitted",
            "derivative_model_training": "permitted",
            "redistribution": "restricted",
            "privacy_or_consent_scope": "Established cell lines only",
            "rights_holder_or_custodian": "Synthetic rights holder",
            "permission_evidence": "Synthetic metadata contract permission declaration",
            "limitations": "Redistribution restricted",
            "decision": "permitted",
        }

    def valid_receipt(self) -> dict:
        receipt = copy.deepcopy(self.template)
        receipt["template_only"] = False
        receipt["template_scope"].update(
            {
                "specification_sha256_to_bind_at_use": sha256(SPECIFICATION_PATH),
                "actual_submission_included": True,
            }
        )
        receipt["submission"].update(
            {
                "receipt_id": "receipt-synthetic-contract",
                "release_id": self.release.name,
                "release_directory": self.release.relative_to(WORKSPACE).as_posix(),
                "submission_status": "evaluated",
                "submission_type": "archived_primary_evidence",
                "received_at": "2026-01-01T00:00:00Z",
                "evaluated_at": "2026-01-01T00:00:00Z",
                "evaluator": "Synthetic contract test",
                "source_description": "Tiny metadata file; no observation content",
                "custodian_or_laboratory": "Synthetic fixture custodian",
                "source_or_final_urls": ["https://example.invalid/metadata.txt"],
                "transfer_provenance": "Generated inside the temporary contract release",
                "acquisition_authorization_reference": "Synthetic test only",
                "contact_authorization_reference": "not_applicable_no_contact",
                "author_or_rights_holder_contact_performed": False,
                "restricted_data_accessed": False,
                "patient_records_used": False,
                "donor_identifiers_collected": False,
            }
        )
        receipt["source_files"] = [
            {
                "source_id": "source-metadata",
                "file_name": "metadata.txt",
                "relative_path": "sources/metadata.txt",
                "source_url": "https://example.invalid/metadata.txt",
                "final_url": "https://example.invalid/metadata.txt",
                "retrieved_or_transferred_at": "2026-01-01T00:00:00Z",
                "retrieval_or_transfer_method": "Synthetic local fixture",
                "custodian": "Synthetic fixture custodian",
                "bytes": self.source_path.stat().st_size,
                "sha256": self.source_sha256,
                "content_type": "text/plain",
                "evidence_class": "metadata_contract_fixture",
                "source_relationship": "Byte-preserved original metadata",
                "raw_processed_digitized_simulated_or_curated": "simulated",
                "processed_from_source_ids": [],
                "transformation_code": None,
                "transformation_code_sha256": None,
                "rights_receipt_id": "rights-numeric_table",
                "human_data_scope": "established_cell_lines_only",
                "clinical_release": False,
            }
        ]
        receipt["rights_assessment"].update(
            {
                "overall_status": "permitted",
                "numeric_table_rights": [self.rights_record("numeric_table")],
                "blot_image_rights": [self.rights_record("blot_image")],
                "instrument_file_rights": [self.rights_record("instrument_file")],
                "sequence_and_clone_record_rights": [self.rights_record("sequence_and_clone_record")],
                "terms_documents": ["source-metadata"],
                "missing_rights_or_limitations": [],
            }
        )
        receipt["biological_contexts"] = [self.context(role) for role in ROLES]
        receipt["replicate_linkage"].update(
            {
                "independent_biological_batch_count": 3,
                "biological_batch_definition": "Independent inoculum and experimental date",
                "independent_batch_dates_or_inocula": ["2026-01-01", "2026-01-08", "2026-01-15"],
                "technical_wells_nested_within_biological_batches": True,
                "informative_post_baseline_timepoint_count": 4,
                "observed_timepoints_hours": list(TIMES),
                "time_zero_definition": "Measured post-seeding baseline",
                "common_initial_count_verified": True,
                "seeded_and_measured_baseline_distinguished": True,
                "randomized_well_positions": True,
                "plate_layout_source_ids": ["source-metadata"],
                "matched_target_and_control_within_each_batch": True,
                "sister_well_groups": self.sister_groups(),
                "unlinked_molecular_observation_ids": [],
                "unlinked_count_observation_ids": [],
                "linkage_status": "passed",
            }
        )
        molecular_true = (
            "pY1248_target_verified", "total_HER2_same_lysate_verified",
            "lane_or_reprobing_relationship_retained", "loading_control_retained",
            "raw_pY1248_and_total_HER2_intensities_available", "raw_numerator_and_denominator_retained",
            "background_correction_retained", "normalization_group_ids_retained", "control_scaling_retained",
            "all_exposures_retained", "linear_range_evidence_available", "saturation_and_censoring_flags_retained",
            "molecular_weight_and_band_identity_retained", "removed_or_cropped_lanes_and_reasons_retained",
            "matched_wt_reference_present", "negative_control_present", "positive_control_present",
            "biological_and_technical_replicates_resolved", "measurement_uncertainty_available",
            "repeatability_evidence_available", "source_compatible_48_hour_harvest_present",
            "longitudinal_molecular_times_linked_to_counts", "relative_endpoint_not_absolute_kinase_rate_acknowledged",
        )
        receipt["molecular_package"].update(
            {
                "observation_table_source_id": "source-metadata",
                "raw_uncropped_image_source_ids": ["source-metadata"],
                "image_acquisition_metadata_source_ids": ["source-metadata"],
                "complete_lane_map_source_ids": ["source-metadata"],
                "raw_densitometry_output_source_ids": ["source-metadata"],
                "antibodies": [
                    self.antibody("antibody-py1248", "pHER2", "Tyr1248"),
                    self.antibody("antibody-total-her2", "total HER2", "none"),
                    self.antibody("antibody-gapdh", "GAPDH loading control", "none"),
                ],
                "normalization_formula": "background-corrected pY1248 / background-corrected total HER2",
                "molecular_timepoints_hours": list(TIMES),
                "molecular_evidence_status": "passed",
            }
        )
        for field in molecular_true:
            receipt["molecular_package"][field] = True
        cellular_true = (
            "absolute_viable_counts_per_well_available", "initial_seeded_count_retained",
            "measured_baseline_count_retained", "actual_times_in_hours_retained",
            "sample_and_suspension_volumes_retained", "dilution_factors_retained",
            "repeated_count_relationships_retained", "segmentation_settings_retained",
            "confluence_and_saturation_retained", "detection_limits_and_censoring_retained",
            "zero_and_negative_findings_retained", "excluded_wells_and_reasons_retained",
            "molecular_sister_well_linkage_complete", "net_growth_not_split_into_proliferation_and_death",
        )
        receipt["cellular_package"].update(
            {
                "observation_table_source_id": "source-metadata",
                "raw_instrument_output_source_ids": ["source-metadata"],
                "count_units": "viable_cells_per_well",
                "count_method": "Automated viable-cell counting",
                "instrument_and_settings": "Synthetic instrument settings",
                "calibration_and_qc_source_ids": ["source-metadata"],
                "viability_definition": "Trypan-blue-excluding viable cells",
                "live_dead_discrimination_method": "Trypan blue exclusion",
                "count_equivalent_used": False,
                "same_context_count_equivalent_calibration": False,
                "absolute_counts_reduced_to_fold_change_only": False,
                "relative_count_normalization_formula": "Absolute count / measured baseline count",
                "longitudinal_count_status": "passed",
            }
        )
        for field in cellular_true:
            receipt["cellular_package"][field] = True
        receipt["death_package"].update(
            {
                "separate_rate_estimation_requested": False,
                "separate_rate_evidence_status": "not_applicable",
            }
        )
        provenance_true = (
            "all_original_files_byte_counted_and_hashed", "source_relationships_complete",
            "plate_and_well_maps_linked", "raw_to_processed_lineage_complete",
            "duplicate_records_identified_without_inflating_biological_n",
            "missing_fields_and_failed_gates_recorded", "existing_q0q1_sources_unchanged",
            "m0_m1_and_historical_seals_unchanged",
        )
        receipt["provenance_integrity"].update(
            {
                "transformation_records": [
                    {
                        "transformation_id": "transformation-byte-preserved-ingest",
                        "input_source_ids": ["source-metadata"],
                        "output_source_ids": ["source-metadata"],
                        "code_path": None,
                        "code_sha256": None,
                        "software_versions": "No content transformation",
                        "executed_at": "2026-01-01T00:00:00Z",
                        "operator": "Synthetic contract fixture",
                        "settings": "Byte-preserving transfer only",
                        "exclusions": [],
                    }
                ],
                "complete_exclusions_log_source_id": "source-metadata",
                "provenance_status": "passed",
            }
        )
        for field in provenance_true:
            receipt["provenance_integrity"][field] = True

        gate_evidence = {
            "provenance_integrity": ["source-metadata", "transformation-byte-preserved-ingest"],
            "intended_use_rights": [
                "rights-numeric_table", "rights-blot_image", "rights-instrument_file", "rights-sequence_and_clone_record"
            ],
            "exact_biological_identity": ["context-target", "context-control", "source-metadata"],
            "culture_context_match": ["context-target", "context-control"],
            "replicate_linkage": [group["sister_well_group_id"] for group in receipt["replicate_linkage"]["sister_well_groups"]],
            "molecular_evidence": ["source-metadata", "antibody-py1248", "antibody-total-her2", "antibody-gapdh"],
            "longitudinal_viable_counts": ["source-metadata"],
            "separate_rate_evidence": [],
        }
        for gate in receipt["gate_results"]:
            gate_id = gate["gate_id"]
            gate["status"] = "not_applicable" if gate_id == "separate_rate_evidence" else "passed"
            gate["evidence_references"] = gate_evidence[gate_id]
            gate["missing_fields"] = []
            gate["failure_reasons"] = []
        receipt["acquisition_decision"].update(
            {
                "acquisition_label": "candidate_for_q3_review",
                "rate_evidence_label": "net_growth_only",
                "decision_rationale": "Synthetic metadata-only contract fixture; review readiness only",
                "evidence_references": ["source-metadata"],
                "missing_mandatory_fields": [],
                "unresolved_blockers": [],
            }
        )
        return receipt

    def validate(self, receipt: dict) -> dict:
        self.receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        return receipt_validator.validate_receipt(receipt, self.receipt_path, WORKSPACE)

    def gate(self, receipt: dict, gate_id: str) -> dict:
        return next(gate for gate in receipt["gate_results"] if gate["gate_id"] == gate_id)

    def error_codes(self, result: dict) -> set[str]:
        return {error["code"] for error in result.get("errors", [])}

    def test_01_valid_q3_candidate_net_growth_only(self) -> None:
        receipt = self.valid_receipt()
        result = self.validate(receipt)
        before = (sha256(self.receipt_path), sha256(self.source_path), sha256(SPECIFICATION_PATH))
        self.assertTrue(result["valid"], json.dumps(result["errors"], indent=2))
        self.assertEqual(result["derived_gate_statuses"]["separate_rate_evidence"], "not_applicable")
        self.assertEqual(result["expected_rate_evidence_label"], "net_growth_only")
        self.assertTrue(result["read_only_verified"])
        self.assertFalse(result["observation_contents_parsed"])
        after = (sha256(self.receipt_path), sha256(self.source_path), sha256(SPECIFICATION_PATH))
        self.assertEqual(before, after)

    def test_02_documented_molecular_insufficiency_is_valid_negative_receipt(self) -> None:
        receipt = self.valid_receipt()
        receipt["molecular_package"]["raw_pY1248_and_total_HER2_intensities_available"] = False
        receipt["molecular_package"]["molecular_evidence_status"] = "failed"
        gate = self.gate(receipt, "molecular_evidence")
        gate["status"] = "failed"
        gate["missing_fields"] = ["raw_pY1248_and_total_HER2_intensities_available"]
        gate["failure_reasons"] = ["Raw numerator and denominator were not supplied"]
        receipt["acquisition_decision"].update(
            {
                "acquisition_label": "metadata_only_insufficient",
                "rate_evidence_label": "not_applicable",
                "missing_mandatory_fields": ["raw_pY1248_and_total_HER2_intensities_available"],
                "unresolved_blockers": ["Molecular evidence is insufficient"],
            }
        )
        result = self.validate(receipt)
        self.assertTrue(result["valid"], json.dumps(result["errors"], indent=2))
        self.assertIn("metadata_only_insufficient", result["allowed_acquisition_labels"])

    def test_03_stale_declared_gate_status_fails(self) -> None:
        receipt = self.valid_receipt()
        gate = self.gate(receipt, "molecular_evidence")
        gate["status"] = "failed"
        gate["failure_reasons"] = ["Stale manual declaration"]
        result = self.validate(receipt)
        self.assertFalse(result["valid"])
        self.assertIn("stale_gate_status", self.error_codes(result))

    def test_04_source_hash_mismatch_fails(self) -> None:
        receipt = self.valid_receipt()
        receipt["source_files"][0]["sha256"] = "0" * 64
        result = self.validate(receipt)
        self.assertFalse(result["valid"])
        self.assertIn("source_hash_mismatch", self.error_codes(result))

    def test_05_source_path_traversal_fails_without_outside_access(self) -> None:
        receipt = self.valid_receipt()
        receipt["source_files"][0]["relative_path"] = "../outside.txt"
        outside = (self.release.parent / "outside.txt").resolve()
        real_stream = receipt_validator._stream_sha256

        def guard_outside(path: Path):
            if Path(path).resolve() == outside:
                raise AssertionError("Validator attempted to access the outside path")
            return real_stream(path)

        with mock.patch.object(receipt_validator, "_stream_sha256", side_effect=guard_outside):
            result = self.validate(receipt)
        self.assertFalse(result["valid"])
        self.assertIn("unsafe_relative_path", self.error_codes(result))

    def test_06_embedded_observation_rows_fail(self) -> None:
        receipt = self.valid_receipt()
        receipt["observation_rows"] = [{"synthetic": "not permitted"}]
        result = self.validate(receipt)
        self.assertFalse(result["valid"])
        self.assertIn("embedded_observation_or_model_payload", self.error_codes(result))
        self.assertFalse(result["observation_contents_parsed"])

    def test_07_acquisition_label_mismatch_fails(self) -> None:
        receipt = self.valid_receipt()
        receipt["acquisition_decision"]["acquisition_label"] = "candidate_for_q2_review"
        result = self.validate(receipt)
        self.assertFalse(result["valid"])
        self.assertIn("acquisition_label_mismatch", self.error_codes(result))

    def test_08_original_template_cannot_self_certify(self) -> None:
        result = receipt_validator.validate_receipt(self.template, TEMPLATE_PATH, WORKSPACE)
        self.assertFalse(result["valid"])
        codes = self.error_codes(result)
        self.assertIn("template_not_completed", codes)
        self.assertIn("actual_submission_required", codes)
        self.assertIn("invalid_submission_status", codes)

    def test_09_requested_inadequate_death_evidence_is_valid_net_growth_only(self) -> None:
        receipt = self.valid_receipt()
        receipt["death_package"].update(
            {
                "separate_rate_estimation_requested": True,
                "observation_table_source_id": "source-metadata",
                "death_time_course_present": False,
                "separate_rate_evidence_status": "failed",
            }
        )
        gate = self.gate(receipt, "separate_rate_evidence")
        gate["status"] = "failed"
        gate["evidence_references"] = ["source-metadata"]
        gate["missing_fields"] = ["death_time_course_present", "death_assay_well_ids"]
        gate["failure_reasons"] = ["Requested death time course and linked sister wells were not supplied"]
        receipt["acquisition_decision"]["unresolved_blockers"] = ["Separate rate evidence remains inadequate"]
        result = self.validate(receipt)
        self.assertTrue(result["valid"], json.dumps(result["errors"], indent=2))
        self.assertEqual(result["expected_rate_evidence_label"], "net_growth_only")
        self.assertIn("candidate_for_q3_review", result["allowed_acquisition_labels"])

    def test_10_unknown_rights_fail_closed_as_valid_negative_receipt(self) -> None:
        receipt = self.valid_receipt()
        rights = receipt["rights_assessment"]["blot_image_rights"][0]
        rights["derivative_model_training"] = "unknown"
        rights["decision"] = "unknown"
        receipt["rights_assessment"]["overall_status"] = "unknown"
        receipt["rights_assessment"]["missing_rights_or_limitations"] = ["Blot-image derivative-model/training rights unknown"]
        gate = self.gate(receipt, "intended_use_rights")
        gate["status"] = "failed"
        gate["missing_fields"] = ["blot_image_rights.derivative_model_training"]
        gate["failure_reasons"] = ["Unknown derivative-model/training permission fails closed"]
        receipt["acquisition_decision"].update(
            {
                "acquisition_label": "metadata_only_rights_unresolved",
                "rate_evidence_label": "not_applicable",
                "missing_mandatory_fields": ["blot_image_rights.derivative_model_training"],
                "unresolved_blockers": ["Intended-use rights are unresolved"],
            }
        )
        result = self.validate(receipt)
        self.assertTrue(result["valid"], json.dumps(result["errors"], indent=2))
        self.assertEqual(result["derived_gate_statuses"]["intended_use_rights"], "failed")
        self.assertEqual(result["expected_rate_evidence_label"], "not_applicable")


if __name__ == "__main__":
    unittest.main()
