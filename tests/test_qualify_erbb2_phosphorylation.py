"""Q2-01/02/19/20/22 workflow, replay and promotion boundaries."""
import copy
import json
from pathlib import Path

import pytest

from onkorag.data.protein_assays.phosphorylation_contract import ENDPOINT
from onkorag.data.spatial_mri.contract import ContractError
from onkorag.integrations.protein_function_evidence import functional_mode_gate
from onkorag.workflows.qualify_erbb2_phosphorylation import (
    _csv_payload, prepare_current_package, run_qualification, verify_measurement_export,
    verify_preparation,
)
from onkorag.workflows.spatial_mri import reimport_artifact
from protein_assay_fixtures import materialize_fixture

ROOT = Path(__file__).resolve().parents[1]


def test_q2_01_current_package_emits_only_blocked_preparation_and_preserves_inputs(tmp_path):
    output = tmp_path / "preparation"
    result = prepare_current_package(root=ROOT, output_dir=output)
    assert result["status"] == "software_prepared"
    assert result["real_data_qualification"] == "blocked"
    assert result["blocker_count"] == 6
    assert sorted(path.name for path in output.iterdir()) == ["q2-preparation-report.json", "q2-preparation-report.md"]
    report = reimport_artifact(output / "q2-preparation-report.json")
    assert report["protected_inputs_unchanged"] is True
    assert report["scientific_qualification"] == "unqualified"
    assert report["observation_files_created"] == []
    assert report["legacy_v1_readiness"]["blocker_count"] == 6
    v2_codes = {row["code"] for row in report["blockers"]}
    legacy_codes = {row["code"] for row in report["legacy_v1_readiness"]["blockers"]}
    assert "sister_well_linkage_unresolved" not in v2_codes
    assert "sister_well_linkage_unresolved" in legacy_codes
    assert "intended_use_rights_unresolved" in legacy_codes
    assert "measurement_processing_rights_unresolved" in v2_codes
    resumed = prepare_current_package(root=ROOT, output_dir=output)
    assert set(resumed["writes"].values()) == {"resumed"}
    assert verify_preparation(output, root=ROOT)["configuration_current"] is True


def test_q2_20_fixture_workflow_replays_deterministically(tmp_path):
    release, observations, _, _ = materialize_fixture(tmp_path / "input")
    output = tmp_path / "output"
    first = run_qualification(release, observations, root=ROOT, output_dir=output, fixture_mode=True)
    assert first["status"] == "measurement_qc_passed"
    assert first["scientific_qualification"] == "synthetic_software_fixture_only"
    assert first["verification"]["status"] == "verified"
    assert (output / "phosphorylation-observations.csv").is_file()
    assert (output / "measurement-pairs.csv").is_file()
    second = run_qualification(release, observations, root=ROOT, output_dir=output, fixture_mode=True)
    assert set(second["writes"].values()) == {"resumed"}
    assert first["configuration_hash"] == second["configuration_hash"]
    assert verify_measurement_export(output, root=ROOT)["dependency_context_current"] is True


@pytest.mark.parametrize("mutation", ["source", "pairing", "normalization", "permission", "profile", "observations"])
def test_q2_20_changed_dependencies_invalidate_stale_output(tmp_path, mutation):
    release_path, observations, release, _ = materialize_fixture(tmp_path / "input")
    output = tmp_path / "output"
    run_qualification(release_path, observations, root=ROOT, output_dir=output, fixture_mode=True)
    if mutation == "source":
        with (tmp_path / "input/native-image.bin").open("ab") as handle:
            handle.write(b"changed source\n")
    elif mutation == "observations":
        rows = json.loads(observations.read_text(encoding="utf-8"))
        rows[0]["corrected_signal"] += 1
        observations.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    else:
        changed = copy.deepcopy(release)
        if mutation == "pairing":
            changed["normalization"]["reference_groups"][0]["control_biological_replicate_ids"].reverse()
        elif mutation == "normalization":
            changed["normalization"]["strategy"] = "matched_control"
        elif mutation == "permission":
            changed["rights_receipts"][0]["derivative_model_training"] = "permitted"
        elif mutation == "profile":
            changed["use_profile"] = "q3_molecular_cellular_linkage_v2"
        release_path.write_text(json.dumps(changed, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with pytest.raises(ContractError):
        verify_measurement_export(output, root=ROOT)


def test_q2_02_invalid_observation_content_emits_parse_rejection_without_tables(tmp_path):
    release_path, observations, _, rows = materialize_fixture(tmp_path / "input")
    rows[0]["analyte"] = "not_a_valid_analyte"
    observations.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    output = tmp_path / "output"
    result = run_qualification(release_path, observations, root=ROOT, output_dir=output, fixture_mode=True)
    assert result["status"] == "measurement_parse_rejected"
    assert not (output / "phosphorylation-observations.csv").exists()
    assert not (output / "measurement-pairs.csv").exists()
    receipt = reimport_artifact(output / "activity-assay-receipt.json")
    assert receipt["measurement_qualified"] is False
    assert result["verification"]["status"] == "verified"


def test_q2_19_synthetic_cannot_run_without_explicit_fixture_mode(tmp_path):
    release, observations, _, _ = materialize_fixture(tmp_path / "input")
    result = run_qualification(release, observations, root=ROOT, output_dir=tmp_path / "output", fixture_mode=False)
    assert result["status"] == "measurement_parse_rejected"
    receipt = reimport_artifact(tmp_path / "output/activity-assay-receipt.json")
    assert receipt["synthetic_fixture"] is True
    assert receipt["scientific_qualification"] == "unqualified"


def test_q2_22_q2_receipt_cannot_unlock_m1_cell_rate_or_clinical_gates(tmp_path):
    release, observations, _, _ = materialize_fixture(tmp_path / "input")
    output = tmp_path / "output"
    run_qualification(release, observations, root=ROOT, output_dir=output, fixture_mode=True)
    receipt = reimport_artifact(output / "activity-assay-receipt.json")
    gate = functional_mode_gate(
        "assay_calibrated_component", assay_records=[receipt], endpoint=ENDPOINT,
        cell_context=receipt["cell_context"][0] if receipt.get("cell_context") else "ctx-V777L",
    )
    assert gate["enabled"] is False
    assert receipt["assay_calibrated_component"] is False
    assert receipt["qualified_activity_and_cell_rate_component"] is False
    assert receipt["eligible_for_cell_rate_fit"] is False
    assert receipt["m1_integration_or_promotion"] == "not_performed"
    assert receipt["patient_genotype_verified"] is False
    assert receipt["clinical_release"] is False


def test_documented_utf8_csv_import_replays(tmp_path):
    release_path, observations, _, rows = materialize_fixture(tmp_path / "input")
    csv_path = tmp_path / "input/observations.csv"
    csv_path.write_bytes(_csv_payload(rows))
    output = tmp_path / "output"
    result = run_qualification(release_path, csv_path, root=ROOT, output_dir=output, fixture_mode=True)
    assert result["status"] == "measurement_qc_passed"
    assert result["verification"]["status"] == "verified"
