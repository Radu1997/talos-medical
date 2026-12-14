"""Q2-02 through Q2-07, Q2-18/19 and v1 migration boundaries."""
import copy
import importlib.util
import sys
from pathlib import Path

import pytest

from onkorag.data.protein_assays.phosphorylation_contract import (
    Q2_PROFILE, Q3_PROFILE, operation_rights, parse_observations, profile_definition,
    q3_linkage_gate, validate_release,
)
from onkorag.data.spatial_mri.contract import ContractError
from protein_assay_fixtures import as_measured, make_fixture

ROOT = Path(__file__).resolve().parents[1]


def test_q2_03_molecular_48h_profile_does_not_require_q3_longitudinal_counts():
    release, rows = as_measured(*make_fixture())
    parsed = parse_observations(rows, release)
    assert parsed["profile"]["profile"] == Q2_PROFILE
    assert parsed["profile"]["requires_longitudinal_viable_counts"] is False
    assert parsed["profile"]["requires_count_well_sister_groups"] is False
    assert parsed["profile"]["fixed_endpoint_requires_four_timepoints"] is False
    assert len(parsed["observations"]) == 36
    release["use_profile"] = Q3_PROFILE
    for row in rows:
        row["use_profile"] = Q3_PROFILE
    validate_release(release)
    assert q3_linkage_gate(release)["status"] == "blocked"
    assert "q3_linkage_missing" in q3_linkage_gate(release)["reasons"]


def test_q2_03_legacy_v1_combined_contract_remains_unchanged():
    path = ROOT / "experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/q2_readiness_preflight.py"
    spec = importlib.util.spec_from_file_location("legacy_q2_preflight_for_migration", path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    assert "replicate_linkage" in module.Q2_REQUIRED_GATES
    result = module.run_preflight(ROOT)
    assert result["schema_version"] == "talos.q2.readiness-preflight.v1"
    assert result["status"] == "blocked"
    assert result["blocker_count"] == 6
    assert result["observation_contents_parsed"] is False


def test_q2_02_metadata_candidate_still_rejects_invalid_analyte_content():
    release, rows = as_measured(*make_fixture())
    rows[0]["analyte"] = "generic_ERBB2_activity"
    with pytest.raises(ContractError, match="invalid_or_missing_analyte|analyte_phosphosite_mismatch"):
        parse_observations(rows, release)
    release, rows = make_fixture()
    del rows[0]["analyte"]
    with pytest.raises(ContractError, match="missing_observation_field"):
        parse_observations(rows, release, fixture_mode=True)


def test_q2_04_processing_permission_does_not_unlock_training():
    release, _ = make_fixture()
    rights = operation_rights(release)
    assert rights["storage"] == "permitted"
    assert rights["processing"] == "permitted"
    assert rights["derivative_model_training"] == "unknown_or_restricted"
    assert rights["measurement_processing_permitted"] is True
    assert rights["eligible_for_activity_fit"] is False


def test_q2_05_unknown_profiles_and_contradictory_versions_fail_closed():
    release, rows = make_fixture()
    with pytest.raises(ContractError, match="unknown_measurement_profile"):
        profile_definition("q2_relaxed_unversioned")
    with pytest.raises(ContractError, match="contradictory_profile_declaration"):
        validate_release(release, profile=Q3_PROFILE, fixture_mode=True)
    rows[0]["use_profile"] = "q2_molecular_measurement_v1"
    with pytest.raises(ContractError, match="observation_profile_mismatch"):
        parse_observations(rows, release, fixture_mode=True)


def test_q2_07_units_treatment_and_double_knockin_are_not_silently_converted():
    release, rows = make_fixture()
    changed = copy.deepcopy(rows)
    changed[0]["egf_unit"] = "ng/µL"
    with pytest.raises(ContractError, match="incompatible_egf_unit"):
        parse_observations(changed, release, fixture_mode=True)
    changed = copy.deepcopy(rows)
    changed[0]["time_hours"] = 48 * 24
    with pytest.raises(ContractError, match="culture_context_mismatch"):
        parse_observations(changed, release, fixture_mode=True)
    changed = copy.deepcopy(rows)
    changed[0]["treatment_status"] = "treated"
    with pytest.raises(ContractError, match="treated_context_rejected"):
        parse_observations(changed, release, fixture_mode=True)
    release["contexts"][0]["PIK3CA_allele_state"] = "engineered E545K double knock-in"
    with pytest.raises(ContractError, match="double_knockin_context_rejected"):
        validate_release(release, fixture_mode=True)


def test_q2_18_incomplete_structure_attribution_is_separate_from_measurement_import():
    release, rows = as_measured(*make_fixture())
    assert all(row["full_sequence_status"] == "incomplete" for row in release["contexts"])
    parsed = parse_observations(rows, release)
    assert len(parsed["observations"]) == 36
    assert parsed["scientific_qualification"] == "unqualified"


@pytest.mark.parametrize("origin", ["figure_derived", "summary_mean_sem", "synthetic"])
def test_q2_19_nonprimary_origins_cannot_qualify_real_measurement(origin):
    release, rows = make_fixture()
    release["execution_purpose"] = "real_measurement_qualification"
    for source in release["source_files"]:
        source["origin"] = origin
    for row in rows:
        row["origin"] = origin
    with pytest.raises(ContractError, match="primary_observation_origin_rejected"):
        parse_observations(rows, release)
