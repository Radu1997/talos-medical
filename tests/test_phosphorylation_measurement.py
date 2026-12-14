"""Q2 numerical acceptance: joins, censoring, controls and covariance."""
import copy
import math

import numpy as np
import pytest

from onkorag.data.protein_assays.phosphorylation_contract import parse_observations
from onkorag.data.spatial_mri.contract import ContractError
from onkorag.evaluation.phosphorylation_measurement import (
    corrected_background, evaluate_measurements, joint_delta_covariance,
    loading_cancelled_ratio, log_ratio_delta_method, qualify_measurements,
)
from protein_assay_fixtures import as_measured, make_fixture


def _evaluate(release, rows):
    return qualify_measurements(rows, release, fixture_mode=release["execution_purpose"] == "software_fixture")


def test_q2_03_complete_molecular_fixture_qualifies_only_declared_measurement():
    release, rows = as_measured(*make_fixture())
    result = _evaluate(release, rows)
    assert result["status"] == "measurement_qualified_for_declared_context"
    assert result["activity_assay_receipt"]["measurement_qualified"] is True
    assert result["activity_assay_receipt"]["assay_calibrated_component"] is False
    assert result["activity_assay_receipt"]["eligible_for_cell_rate_fit"] is False
    assert result["activity_assay_receipt"]["eligible_for_activity_fit"] is False
    assert result["activity_assay_receipt"]["held_out_evaluation"] == "not_run"
    assert result["measurement_qc"]["target_biological_batch_count"] == 3


def test_q2_06_scrambled_rows_replay_and_cross_lysate_pair_rejects():
    release, rows = as_measured(*make_fixture())
    forward = _evaluate(release, rows)
    backward = _evaluate(release, list(reversed(rows)))
    assert forward == backward
    changed = copy.deepcopy(rows)
    changed[1]["lysate_id"] = "unrelated-lysate"
    with pytest.raises(ContractError, match="cross_lysate_or_context_pair_rejected"):
        parse_observations(changed, release)


def test_q2_08_background_arithmetic_and_double_subtraction_detection():
    row = {"raw_integrated_signal": 200.0, "background_value": 2.0,
           "background_formula": "per_pixel", "roi_area": 10.0, "corrected_signal": 180.0}
    assert corrected_background(row)["corrected_signal"] == 180.0
    integrated = {**row, "background_value": 20.0, "background_formula": "integrated"}
    assert corrected_background(integrated)["corrected_signal"] == 180.0
    with pytest.raises(ContractError, match="double_background_subtraction_detected"):
        corrected_background({**row, "corrected_signal": 160.0})


@pytest.mark.parametrize("kind", ["zero", "negative", "below_loq", "saturated"])
def test_q2_09_unquantifiable_denominator_and_censored_numerator(kind):
    release, rows = as_measured(*make_fixture(batches=1))
    target = next(row for row in rows if row["observation_id"] == "h-V777L-batch-1-view-1")
    phospho = next(row for row in rows if row["observation_id"] == "p-V777L-batch-1-view-1")
    if kind in {"zero", "negative"}:
        corrected = 0.0 if kind == "zero" else -2.0
        target["corrected_signal"] = corrected
        target["raw_integrated_signal"] = corrected + target["roi_area"] * target["background_value"]
    elif kind == "below_loq":
        target["quantification_status"] = "below_loq"
    else:
        phospho["saturation_status"] = "saturated"
    result = _evaluate(release, rows)
    pair = result["pairs"]["p-V777L-batch-1-view-1"]
    assert pair["ratio"] is None and pair["log_ratio"] is None
    assert pair["status"] in {"unquantifiable", "censored"}
    assert result["status"] == "measurement_qc_failed"


def test_q2_10_cross_gain_requires_calibration_and_calibrated_contrast_recovers():
    release, rows = as_measured(*make_fixture())
    uncalibrated = copy.deepcopy(release)
    uncalibrated["detector_calibrations"] = [row for row in release["detector_calibrations"] if row["calibration_id"] != "cal-p"]
    result = _evaluate(uncalibrated, rows)
    assert result["status"] == "measurement_qc_failed"
    assert any("common_response_calibration_missing" in pair["issues"] for pair in result["pairs"].values())
    release["detector_calibrations"][0]["scale_factor"] = 0.5
    calibrated = _evaluate(release, rows)
    target_pair = calibrated["pairs"]["p-V777L-batch-1-view-1"]
    assert target_pair["ratio"] == pytest.approx(1.0)
    assert target_pair["fold_change"] == pytest.approx(2.0)


def test_q2_11_shared_loading_control_cancels_once():
    result = loading_cancelled_ratio(200, 100, 50)
    assert result["ratio"] == 2.0
    assert result["loading_normalized_ratio"] == 2.0
    assert result["independent_loading_error_terms_added"] == 0
    release, rows = as_measured(*make_fixture())
    changed = copy.deepcopy(rows)
    changed[0]["loading_normalized_signal"] /= 100.0
    evaluated = _evaluate(release, changed)
    assert any("double_or_incorrect_loading_normalization" in pair["issues"] for pair in evaluated["pairs"].values())


def test_q2_12_distinct_controls_and_frozen_shared_reference_are_honored():
    release, rows = as_measured(*make_fixture())
    result = _evaluate(release, rows)
    assert result["contrasts"][0]["control_clone_ids"] == ["WT1", "WT2"]
    changed = copy.deepcopy(rows)
    for row in changed:
        if row["clone_id"] == "WT2" and row["analyte"] == "pHER2_Y1248":
            row["corrected_signal"] *= 2
            row["raw_integrated_signal"] = row["corrected_signal"] + row["roi_area"] * row["background_value"]
            row["loading_normalized_signal"] *= 2
    adjusted = _evaluate(release, changed)
    pair = adjusted["pairs"]["p-V777L-batch-1-view-1"]
    assert pair["fold_change"] == pytest.approx(math.sqrt(2.0))
    assert pair["control_observation_ids"] == ["p-WT1-batch-1-view-1", "p-WT2-batch-1-view-1"]


def test_q2_13_duplicate_raw_view_rejected_and_technical_views_do_not_inflate_n():
    release, rows = make_fixture(batches=1, technical=8)
    result = _evaluate(release, rows)
    unit = result["biological_units"]["br-V777L-batch-1"]
    assert unit["technical_pair_count"] == 8
    assert unit["biological_sample_count"] == 1
    assert result["status"] == "biological_repeatability_not_established"
    duplicate = copy.deepcopy(rows[0])
    duplicate["observation_id"] = "renamed-duplicate"
    with pytest.raises(ContractError, match="raw_evidence_reused_under_new_id"):
        parse_observations(rows + [duplicate], release, fixture_mode=True)


def test_q2_14_delta_method_and_shared_reference_match_independent_monte_carlo():
    moments = log_ratio_delta_method(100, 50, 16, 9, 6)
    assert moments["log_ratio_variance"] == pytest.approx(0.0028)
    analytic = joint_delta_covariance([0.04, 0.09], 0.01)
    np.testing.assert_allclose(analytic, [[0.05, 0.01], [0.01, 0.10]], atol=1e-12)
    rng = np.random.default_rng(71248)
    shared = rng.normal(0, math.sqrt(0.01), 150000)
    target_1 = rng.normal(0, math.sqrt(0.04), 150000)
    target_2 = rng.normal(0, math.sqrt(0.09), 150000)
    simulated = np.cov(np.stack((target_1 - shared, target_2 - shared)), ddof=1)
    np.testing.assert_allclose(simulated, analytic, atol=0.0005)


def test_q2_15_many_technical_views_leave_biological_precision_unresolved():
    release, rows = as_measured(*make_fixture(batches=1, technical=12))
    result = _evaluate(release, rows)
    assert result["status"] == "biological_repeatability_not_established"
    assert result["measurement_uncertainty"]["biological_precision_status"] == "biological_precision_not_established"
    assert result["measurement_uncertainty"]["bootstrap"]["draws"] == 0
    interval = result["measurement_uncertainty"]["biological_intervals"][0]
    assert interval["interval_kind"] == "descriptive_range_not_confidence_interval"
    assert interval["small_sample_status"] == "biological_precision_not_established"


@pytest.mark.parametrize("ratio", [0.5, 1.0])
def test_q2_16_negative_and_null_effects_can_pass_measurement_qc(ratio):
    release, rows = as_measured(*make_fixture(target_ratio=ratio))
    result = _evaluate(release, rows)
    assert result["status"] == "measurement_qualified_for_declared_context"
    assert result["pairs"]["p-V777L-batch-1-view-1"]["fold_change"] == pytest.approx(ratio)
    assert result["measurement_qc"]["activation_or_significance_required_for_qc"] is False


def test_q2_17_ratio_above_one_is_not_clipped_or_occupancy():
    release, rows = as_measured(*make_fixture(target_ratio=4.0))
    result = _evaluate(release, rows)
    pair = result["pairs"]["p-V777L-batch-1-view-1"]
    assert pair["ratio"] == pytest.approx(4.0)
    assert pair["fold_change"] == pytest.approx(4.0)
    assert result["normalization_receipt"]["absolute_site_occupancy"] is False
    assert result["activity_assay_receipt"]["identity_attribution"]["heterozygous_divide_by_two_applied"] is False


def test_q2_18_missing_lot_and_structure_remain_limitations_not_fabricated_fields():
    release, rows = as_measured(*make_fixture())
    for row in rows:
        if row["analyte"] == "pHER2_Y1248":
            row["lot_status"] = "unknown"
            row["lot_value"] = "unknown"
    result = _evaluate(release, rows)
    assert result["status"] == "measurement_qualified_for_declared_context"
    assert result["measurement_qc"]["reagent_specific_qc_limitations"]
    assert result["activity_assay_receipt"]["identity_attribution"]["exact_full_sequence_attribution"] is False
    assert result["activity_assay_receipt"]["identity_attribution"]["structure_reuse_authorized"] is False


def test_q2_21_insufficient_batches_is_descriptive_not_bootstrapped_confidence():
    release, rows = as_measured(*make_fixture(batches=2))
    result = _evaluate(release, rows)
    assert result["status"] == "biological_repeatability_not_established"
    assert result["activity_assay_receipt"]["measurement_qualified"] is False
    assert result["measurement_uncertainty"]["biological_precision_status"] == "biological_precision_not_established"
    assert all(interval["interval_kind"] != "independent_batch_cluster_bootstrap_percentile"
               for interval in result["measurement_uncertainty"]["biological_intervals"])
