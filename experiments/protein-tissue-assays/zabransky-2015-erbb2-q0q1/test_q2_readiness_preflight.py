"""Metadata-only tests for the fail-closed Q2 readiness preflight."""

from __future__ import annotations

import json
import unittest

import q2_readiness_preflight as preflight
import test_validate_acquisition_receipt as receipt_fixture


WORKSPACE = receipt_fixture.WORKSPACE


class Q2ReadinessPreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture = receipt_fixture.AcquisitionReceiptContractTests("test_01_valid_q3_candidate_net_growth_only")
        self.fixture.setUp()

    def tearDown(self) -> None:
        self.fixture.tearDown()

    def write_receipt(self, receipt: dict) -> None:
        self.fixture.receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")

    def test_01_current_public_package_is_blocked(self) -> None:
        result = preflight.run_preflight(WORKSPACE)
        codes = {item["code"] for item in result["blockers"]}
        self.assertFalse(result["ready_for_q2"])
        self.assertEqual(result["status"], "blocked")
        self.assertIn("intended_use_rights_unresolved", codes)
        self.assertIn("exact_clone_identity_unresolved", codes)
        self.assertIn("raw_molecular_replicates_unavailable", codes)
        self.assertIn("sister_well_linkage_unresolved", codes)
        self.assertFalse(result["q2_started"])
        self.assertEqual(result["scientific_qualification"], "unqualified")
        self.assertTrue(result["input_metadata_files_unchanged"])

    def test_02_valid_candidate_receipt_is_ready_for_separate_q2_authorization(self) -> None:
        receipt = self.fixture.valid_receipt()
        self.write_receipt(receipt)
        result = preflight.run_preflight(WORKSPACE, self.fixture.receipt_path)
        self.assertTrue(result["ready_for_q2"], json.dumps(result, indent=2))
        self.assertEqual(result["blocker_count"], 0)
        self.assertEqual(result["receipt_validation"]["acquisition_label"], "candidate_for_q3_review")
        self.assertTrue(result["receipt_validation"]["read_only_verified"])
        self.assertEqual(result["scientific_qualification"], "unqualified")
        self.assertFalse(result["eligible_for_activity_fit"])
        self.assertFalse(result["q2_started"])
        self.assertFalse(result["observation_contents_parsed"])

    def test_03_valid_insufficient_receipt_does_not_unlock_q2(self) -> None:
        receipt = self.fixture.valid_receipt()
        receipt["molecular_package"]["raw_pY1248_and_total_HER2_intensities_available"] = False
        receipt["molecular_package"]["molecular_evidence_status"] = "failed"
        gate = self.fixture.gate(receipt, "molecular_evidence")
        gate["status"] = "failed"
        gate["missing_fields"] = ["raw_pY1248_and_total_HER2_intensities_available"]
        gate["failure_reasons"] = ["Raw replicate measurements were not supplied"]
        receipt["acquisition_decision"].update(
            {
                "acquisition_label": "metadata_only_insufficient",
                "rate_evidence_label": "not_applicable",
                "missing_mandatory_fields": ["raw_pY1248_and_total_HER2_intensities_available"],
                "unresolved_blockers": ["Molecular evidence is insufficient"],
            }
        )
        self.write_receipt(receipt)
        result = preflight.run_preflight(WORKSPACE, self.fixture.receipt_path)
        codes = {item["code"] for item in result["blockers"]}
        self.assertTrue(result["receipt_validation"]["valid"])
        self.assertFalse(result["ready_for_q2"])
        self.assertIn("required_gate_not_passed:molecular_evidence", codes)
        self.assertIn("acquisition_label_not_candidate", codes)
        self.assertFalse(result["q2_started"])

    def test_04_invalid_receipt_does_not_unlock_q2(self) -> None:
        receipt = self.fixture.valid_receipt()
        gate = self.fixture.gate(receipt, "molecular_evidence")
        gate["status"] = "failed"
        gate["failure_reasons"] = ["Stale declaration"]
        self.write_receipt(receipt)
        result = preflight.run_preflight(WORKSPACE, self.fixture.receipt_path)
        codes = {item["code"] for item in result["blockers"]}
        self.assertFalse(result["receipt_validation"]["valid"])
        self.assertFalse(result["ready_for_q2"])
        self.assertIn("acquisition_receipt_invalid", codes)
        self.assertFalse(result["q2_started"])
        self.assertFalse(result["observation_contents_parsed"])


if __name__ == "__main__":
    unittest.main()
