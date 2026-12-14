"""Weighted joint-draw propagation and explicit scenario-uncertainty summaries.

Weights describe numerical integration or a disclosed sensitivity convention,
not biological prevalence. No independent-input causal/Sobol interpretation is
made for correlated draws. Observation noise is separate from latent variation.
"""
from __future__ import annotations

import math

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError, sha256_json

SCHEMA = "talos.protein-tissue-uncertainty.v1"
INTERVAL_KINDS = {"scenario_range", "prior_predictive", "posterior_credible", "predictive_observation"}


def normalize_weights(weights, *, duplicate_groups=None):
    values = np.asarray(weights, dtype=np.float64)
    if values.ndim != 1 or not len(values) or not np.isfinite(values).all() or np.any(values < 0):
        raise ContractError("invalid_draw_weights")
    if values.sum() <= 0:
        raise ContractError("invalid_draw_weights")
    values = values / values.sum()
    if duplicate_groups is not None:
        groups = list(duplicate_groups)
        if len(groups) != len(values):
            raise ContractError("duplicate_group_shape_mismatch")
        identities = [sha256_json(value) if not isinstance(value, str) else value for value in groups]
        result = np.zeros_like(values)
        for identity in sorted(set(identities)):
            selected = np.asarray([value == identity for value in identities])
            result[selected] = values[selected].sum() / selected.sum()
        values = result
    return values / values.sum()


def validate_joint_draws(draw_ids, weights, parameters):
    ids = list(draw_ids)
    if not ids or len(set(ids)) != len(ids) or not all(isinstance(value, str) and value for value in ids):
        raise ContractError("invalid_joint_draw_ids")
    weights = normalize_weights(weights)
    arrays = {}
    for name, values in parameters.items():
        array = np.asarray(values)
        if len(array) != len(ids) or (array.dtype.kind == "f" and not np.isfinite(array).all()):
            raise ContractError("joint_draw_shape_mismatch", name)
        arrays[name] = array
    return {"joint_draw_ids": ids, "draw_weight": weights, "parameters": arrays,
            "joint_dependence_preserved": True, "independent_resampling_performed": False}


def _draw_array(values):
    array = np.asarray(values, dtype=np.float64)
    if array.ndim < 1 or not len(array) or not np.isfinite(array).all():
        raise ContractError("invalid_joint_draw_values")
    return array


def weighted_mean(values, weights):
    array = _draw_array(values)
    weights = normalize_weights(weights)
    if len(array) != len(weights):
        raise ContractError("draw_weight_shape_mismatch")
    return np.tensordot(weights, array, axes=(0, 0))


def weighted_variance(values, weights):
    array = _draw_array(values)
    mean = weighted_mean(array, weights)
    return weighted_mean((array - mean)**2, weights)


def weighted_quantile(values, quantiles, weights):
    array = _draw_array(values)
    weights = normalize_weights(weights)
    if len(array) != len(weights):
        raise ContractError("draw_weight_shape_mismatch")
    probabilities = np.asarray(quantiles, dtype=np.float64)
    if np.any(~np.isfinite(probabilities)) or np.any((probabilities < 0) | (probabilities > 1)):
        raise ContractError("invalid_interval_level")
    flat = array.reshape(len(array), -1)
    order = np.argsort(flat, axis=0)
    sorted_values = np.take_along_axis(flat, order, axis=0)
    sorted_weights = np.take_along_axis(np.broadcast_to(weights[:, None], flat.shape), order, axis=0)
    cumulative = np.cumsum(sorted_weights, axis=0)
    output = np.empty(probabilities.shape + flat.shape[1:], dtype=np.float64)
    for column in range(flat.shape[1]):
        indices = np.searchsorted(cumulative[:, column], probabilities, side="left")
        indices = np.clip(indices, 0, len(array) - 1)
        output[..., column] = sorted_values[indices, column]
    return output.reshape(probabilities.shape + array.shape[1:])


def summarize_draws(values, weights, *, level=0.90, interval_kind="scenario_range",
                    interval_target="tissue_viable_fraction"):
    if (isinstance(level, bool) or not isinstance(level, (int, float))
            or not math.isfinite(level) or not 0 < level < 1):
        raise ContractError("invalid_interval_level")
    if interval_kind not in INTERVAL_KINDS:
        raise ContractError("invalid_interval_kind")
    alpha = (1 - level) / 2
    lower, upper = weighted_quantile(values, [alpha, 1 - alpha], weights)
    return {
        "estimate": weighted_mean(values, weights), "lower": lower, "upper": upper,
        "level": float(level), "interval_kind": interval_kind, "interval_target": interval_target,
        "coverage": "pointwise_not_simultaneous_whole_map",
        "biological_calibration": "not_established" if interval_kind == "scenario_range" else "requires_external_receipt",
        "clinical_release": False,
    }


def regional_draw_statistics(values, region_ids, physical_weights):
    """Aggregate each joint draw first, using declared physical support weights."""
    array = _draw_array(values)
    if array.ndim < 2:
        raise ContractError("regional_values_require_draw_and_spot_axes")
    regions = np.asarray(region_ids)
    support = np.asarray(physical_weights, dtype=np.float64)
    if regions.shape != (array.shape[1],) or support.shape != (array.shape[1],):
        raise ContractError("regional_support_shape_mismatch")
    if not np.isfinite(support).all() or np.any(support <= 0):
        raise ContractError("invalid_regional_support_weights")
    result = {}
    for region in sorted(set(regions.tolist())):
        selected = regions == region
        weights = support[selected] / support[selected].sum()
        result[str(region)] = np.einsum("s,ds...->d...", weights, array[:, selected])
    return result


def conditional_variance_decomposition(latent_mean, within_variance, weights):
    """Law of total variance for a declared latent/observation hierarchy."""
    mean = _draw_array(latent_mean)
    within = _draw_array(within_variance)
    if mean.shape != within.shape or np.any(within < 0):
        raise ContractError("invalid_conditional_variance")
    latent = weighted_variance(mean, weights)
    observation = weighted_mean(within, weights)
    return {
        "latent_variance": latent, "observation_variance": observation,
        "total_variance": latent + observation,
        "identity": "E[Var(Y|Theta)] + Var(E[Y|Theta])",
        "causal_attribution": False, "clinical_release": False,
    }


def effective_sample_size(weights, *, duplicate_groups=None):
    weights = normalize_weights(weights)
    if duplicate_groups is not None:
        if len(duplicate_groups) != len(weights):
            raise ContractError("duplicate_group_shape_mismatch")
        groups = [value if isinstance(value, str) else sha256_json(value) for value in duplicate_groups]
        # Collapse replicated records to their aggregate group mass before ESS.
        # normalize_weights(..., duplicate_groups=...) redistributes that mass
        # across storage copies; applying it here would inflate the ESS again.
        weights = np.asarray([weights[np.asarray([other == group for other in groups])].sum()
                              for group in sorted(set(groups))])
    return float(1 / np.sum(weights**2))


def monte_carlo_diagnostics(values, weights, *, duplicate_groups=None):
    array = _draw_array(values)
    weights = normalize_weights(weights, duplicate_groups=duplicate_groups)
    ess = effective_sample_size(weights, duplicate_groups=duplicate_groups)
    variance = weighted_variance(array, weights)
    return {
        "stored_draws": len(array), "effective_sample_size": ess,
        "weighted_mean_standard_error": np.sqrt(variance / ess),
        "interpretation": "numerical_integration_error_only_not_biological_interval_shrinking",
        "replicated_records_add_evidence": False,
    }


def paired_delta(baseline, perturbed, *, baseline_draw_ids, perturbed_draw_ids):
    baseline, perturbed = _draw_array(baseline), _draw_array(perturbed)
    if baseline.shape != perturbed.shape or list(baseline_draw_ids) != list(perturbed_draw_ids):
        raise ContractError("paired_draw_mismatch")
    return perturbed - baseline


def weighted_association(values, outcomes, weights):
    """Weighted linear association under the authored joint scenario distribution."""
    values, outcomes = _draw_array(values), _draw_array(outcomes)
    if values.shape != outcomes.shape:
        raise ContractError("association_shape_mismatch")
    variance_x, variance_y = weighted_variance(values, weights), weighted_variance(outcomes, weights)
    if np.any(variance_x <= 0) or np.any(variance_y <= 0):
        return np.zeros_like(variance_x)
    covariance = weighted_mean((values - weighted_mean(values, weights))
                               * (outcomes - weighted_mean(outcomes, weights)), weights)
    result = covariance / np.sqrt(variance_x * variance_y)
    return np.clip(result, -1, 1)
