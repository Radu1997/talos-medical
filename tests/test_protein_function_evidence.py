import copy

import numpy as np
import pytest

from onkorag.integrations.protein_function_evidence import (
    audit_index, functional_mode_gate, geometric_descriptors, inspect_structure,
    region_protein_links,
)
from onkorag.workflows.ispy1_synthetic_st import ROOT


@pytest.fixture(scope="module")
def audited():
    return audit_index(ROOT)


def test_complete_erbb2_audit_uses_actual_cif_and_never_assigns_wt(audited):
    audit, _ = audited
    assert audit["index_entries"] == 31
    assert audit["target_entries"] == 3
    assert len(audit["reference_view_eligible_job_ids"]) == 3
    assert audit["distinct_coordinate_count"] == 3
    assert audit["exact_duplicate_coordinate_groups"] == []
    for row in audit["entries"]:
        if row["gene"] != "ERBB2":
            assert row["status"] == "excluded_non_target"
            continue
        assert row["sequence_length"] == 1255
        assert row["index_length"] == 1241
        assert row["index_length_mismatch"] is True
        assert row["wild_type_status"] == "unknown"
        assert row["mutation_label"] is None
        assert row["context"]["exact_context_qualified"] is False
        assert row["context"]["msa_status"] == "unavailable"
        assert row["context"]["checkpoint"] is None
        assert row["functional_calibration_status"] == "blocked_no_qualified_assay"
    differences = [row["sequence_comparison"]["different_residues"] for row in audit["entries"]
                   if row["gene"] == "ERBB2"]
    assert differences[0] == []
    assert any(differences[1]) and any(differences[2])


def test_wrong_sequence_and_chain_fail_exact_reuse(audited):
    audit, geometry = audited
    job = audit["reference_view_eligible_job_ids"][0]
    row = next(row for row in audit["entries"] if row.get("job_id") == job)
    sequence = geometry[job]["sequence"]
    changed, _ = inspect_structure(ROOT / row["source"]["relative"], row, root=ROOT,
                                   expected_sequence="A" + sequence[1:])
    assert changed["status"] == "excluded_qc_failed"
    assert "sequence_mismatch" in changed["qc"]["reasons"]
    wrong_chain, _ = inspect_structure(ROOT / row["source"]["relative"], row, root=ROOT,
                                       expected_chains=["B"])
    assert wrong_chain["status"] == "excluded_qc_failed"
    assert "wrong_chain" in wrong_chain["qc"]["reasons"]


def test_ca_geometric_features_are_rigid_motion_invariant(audited):
    _, geometry = audited
    first = next(iter(geometry.values()))
    indices = [0, 100, 755, 1254]
    baseline = geometric_descriptors(first, indices)
    rotation = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    moved = {**first, "ca_coordinates": first["ca_coordinates"] @ rotation.T + [13, -7, 22]}
    transformed = geometric_descriptors(moved, indices)
    assert transformed["radius_of_gyration_angstrom"] == pytest.approx(baseline["radius_of_gyration_angstrom"])
    assert transformed["maximum_ca_distance_angstrom"] == pytest.approx(baseline["maximum_ca_distance_angstrom"])
    for before, after in zip(baseline["per_residue"], transformed["per_residue"]):
        assert before["residue_number"] == after["residue_number"]
        for cutoff in (6, 8, 10):
            assert before[f"neighbours_{cutoff}a"] == after[f"neighbours_{cutoff}a"]
        assert before["distance_from_centroid_angstrom"] == pytest.approx(after["distance_from_centroid_angstrom"])


def test_confidence_and_legacy_score_do_not_change_geometry_or_enable_function(audited):
    audit, geometry = audited
    first = next(iter(geometry.values()))
    baseline = geometric_descriptors(first, [0, 100])
    changed = geometric_descriptors({**first, "plddt": first["plddt"] * 0}, [0, 100])
    assert changed == baseline
    gate = functional_mode_gate("assay_calibrated_component", structure_audit=audit,
                                assay_records=[], endpoint="phosphorylation", cell_context="breast")
    assert gate["enabled"] is False
    assert gate["reason"] == "no_compatible_held_out_assay"
    assert functional_mode_gate("validated_tissue_prediction")["enabled"] is False
    assert functional_mode_gate("assumed_scenario")["enabled"] is True


def test_region_link_is_reference_transfer_not_patient_protein(audited):
    audit, geometry = audited
    links = region_protein_links(ROOT / "experiments/ispy1-spatial-mri/ISPY1_1002", audit, geometry)
    assert links["selected_spots"] > 0
    assert links["linkage_origin"].startswith("reference_transfer")
    assert links["patient_genotype_verified"] is False
    assert links["protein_presence"] == "inferred_from_synthetic_rna"
    assert links["measured_patient_protein"] is False
    assert links["protein_abundance"] is None
    assert links["functional_effect"] is None
    assert len(links["structure_job_ids"]) == 3
    assert all(row["origin"] == "synthetic" and row["observed"] is False for row in links["links"])
