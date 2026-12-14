import numpy as np
import pytest

from onkorag.data.spatial_mri.contract import ContractError
from onkorag.model.protein_tissue_uncertainty import (
    conditional_variance_decomposition, effective_sample_size, monte_carlo_diagnostics,
    normalize_weights, paired_delta, regional_draw_statistics, summarize_draws,
    validate_joint_draws, weighted_mean, weighted_quantile,
)


def test_unequal_two_component_mixture_and_split_duplicate_weights():
    values = np.array([0.0, 10.0])
    weights = np.array([0.75, 0.25])
    assert weighted_mean(values, weights) == 2.5
    assert weighted_quantile(values, [0.5, 0.9], weights).tolist() == [0.0, 10.0]
    duplicated = np.array([0.0, 0.0, 10.0, 10.0])
    duplicated_weights = np.array([0.375, 0.375, 0.125, 0.125])
    assert weighted_mean(duplicated, duplicated_weights) == 2.5
    assert np.array_equal(weighted_quantile(values, [0.05, 0.5, 0.95], weights),
                          weighted_quantile(duplicated, [0.05, 0.5, 0.95], duplicated_weights))


def test_duplicate_groups_do_not_inflate_effective_sample_size():
    groups = ["a", "a", "b", "b"]
    original_weights = [0.375, 0.375, 0.125, 0.125]
    weights = normalize_weights(original_weights, duplicate_groups=groups)
    # Preserve the original group masses; normalizing storage copies a second
    # time must not reinterpret replicated records as equiprobable groups.
    assert effective_sample_size(weights, duplicate_groups=groups) == pytest.approx(1 / (0.75**2 + 0.25**2))
    assert effective_sample_size(original_weights, duplicate_groups=groups) == pytest.approx(1 / (0.75**2 + 0.25**2))
    first = monte_carlo_diagnostics([0, 10], [0.75, 0.25])
    replicated = monte_carlo_diagnostics([0, 0, 10, 10], original_weights, duplicate_groups=groups)
    assert replicated["effective_sample_size"] == first["effective_sample_size"]
    assert replicated["weighted_mean_standard_error"] == first["weighted_mean_standard_error"]


def test_joint_draws_preserve_dependence_and_reject_mismatched_pairs():
    draws = validate_joint_draws(["a", "b"], [0.5, 0.5], {"activity": [1, 2], "abundance": [2, 1]})
    assert draws["joint_dependence_preserved"] is True
    assert draws["independent_resampling_performed"] is False
    with pytest.raises(ContractError, match="paired_draw_mismatch"):
        paired_delta([1, 2], [2, 3], baseline_draw_ids=["a", "b"], perturbed_draw_ids=["b", "a"])


def test_replicated_scenario_support_does_not_shrink_biological_interval():
    values = np.array([0.2, 0.8])
    weights = np.array([0.5, 0.5])
    baseline = summarize_draws(values, weights, level=0.9)
    replicated = summarize_draws(np.repeat(values, 10), np.repeat(weights / 10, 10), level=0.9)
    assert replicated["lower"] == baseline["lower"]
    assert replicated["upper"] == baseline["upper"]
    assert baseline["interval_kind"] == "scenario_range"
    assert baseline["coverage"] == "pointwise_not_simultaneous_whole_map"
    with pytest.raises(ContractError, match="invalid_interval_kind"):
        summarize_draws(values, weights, interval_kind="calibrated_posterior")


def test_conditional_variance_decomposition_matches_independent_calculation():
    result = conditional_variance_decomposition([0.0, 2.0], [1.0, 1.0], [0.5, 0.5])
    assert result["latent_variance"] == 1
    assert result["observation_variance"] == 1
    assert result["total_variance"] == 2
    assert result["causal_attribution"] is False


def test_region_statistics_are_per_draw_physical_weighted_means():
    values = np.array([[[1.0], [3.0]], [[3.0], [5.0]]])
    regions = regional_draw_statistics(values, ["tumor", "tumor"], [1.0, 3.0])
    assert regions["tumor"].shape == (2, 1)
    assert regions["tumor"][:, 0].tolist() == [2.5, 4.5]
    summary = summarize_draws(regions["tumor"][:, 0], [0.5, 0.5])
    assert summary["estimate"] == 3.5
    assert summary["lower"] == 2.5 and summary["upper"] == 4.5


def test_unavailable_or_invalid_weights_fail_closed():
    with pytest.raises(ContractError, match="invalid_draw_weights"):
        normalize_weights([0.0, 0.0])
    with pytest.raises(ContractError, match="invalid_joint_draw_ids"):
        validate_joint_draws(["same", "same"], [0.5, 0.5], {})
