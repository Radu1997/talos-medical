"""Explicit molecular-rate scenarios and coarse tissue occupancy dynamics.

The fixed-domain viable/necrotic/remaining compartments are authored numerical
scenarios. They are not cell counts, physical tumor growth, or calibrated
protein-driven patient predictions. Structure confidence is not an input.
"""
from __future__ import annotations

import math

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError

SCHEMA = "talos.protein-tissue-dynamics.v1"
STATE_NAMES = ("tissue_viable_fraction", "tissue_necrotic_fraction", "tissue_remaining_fraction")
MODEL_FORMS = ("multiplicative_v1", "saturating_v1")


def time_to_days(value, unit):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ContractError("invalid_time")
    factors = {"day": 1.0, "days": 1.0, "day^-1": None, "s": 1 / 86400,
               "seconds": 1 / 86400, "hour": 1 / 24, "hours": 1 / 24}
    if unit not in factors or factors[unit] is None:
        raise ContractError("incompatible_time_units", str(unit))
    return float(value * factors[unit])


def rate_to_per_day(value, unit):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ContractError("invalid_rate")
    factors = {"day^-1": 1.0, "s^-1": 86400.0, "hour^-1": 24.0}
    if unit not in factors:
        raise ContractError("incompatible_rate_units", str(unit))
    return float(value * factors[unit])


def _array(value, name, *, nonnegative=True):
    result = np.asarray(value, dtype=np.float64)
    if not np.isfinite(result).all() or (nonnegative and np.any(result < 0)):
        raise ContractError("invalid_" + name)
    return result


def validate_initial_state(initial):
    state = _array(initial, "initial_state")
    if state.ndim != 2 or state.shape[1] != 3 or not len(state):
        raise ContractError("invalid_initial_state")
    if not np.allclose(state.sum(axis=1), 1.0, rtol=0, atol=1e-9):
        raise ContractError("initial_state_simplex_mismatch")
    return state


def molecular_rates(*, activity, abundance, cell_context, base_proliferation_per_day,
                    death_per_day, clearance_per_day, model_form="multiplicative_v1",
                    oxygen=None, oxygen_proliferation_floor=0.25,
                    oxygen_death_multiplier=0.5, saturation_scale=1.0):
    """Map authored molecular/context inputs to shared regional rate parameters.

    Activity and abundance remain separate: their products can be nonidentifiable
    from tissue output. No structure feature or pLDDT argument is accepted.
    """
    if model_form not in MODEL_FORMS:
        raise ContractError("unsupported_tissue_model_form", model_form)
    activity, abundance, context = (_array(value, name) for value, name in (
        (activity, "activity"), (abundance, "abundance"), (cell_context, "cell_context")))
    try:
        activity, abundance, context = np.broadcast_arrays(activity, abundance, context)
    except ValueError as error:
        raise ContractError("molecular_draw_shape_mismatch") from error
    if np.any(activity <= 0) or np.any(abundance <= 0) or np.any(context <= 0):
        raise ContractError("molecular_scenario_values_must_be_positive")
    scalar_rates = [base_proliferation_per_day, death_per_day, clearance_per_day,
                    oxygen_proliferation_floor, oxygen_death_multiplier, saturation_scale]
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0
           for value in scalar_rates):
        raise ContractError("invalid_tissue_rate_parameters")
    if not 0 <= oxygen_proliferation_floor <= 1 or saturation_scale <= 0:
        raise ContractError("invalid_tissue_rate_parameters")
    product = activity * abundance
    if model_form == "multiplicative_v1":
        modulation = product
    else:
        modulation = product / (saturation_scale + product)
    if oxygen is None:
        oxygen_factor = np.ones_like(modulation)
        death_factor = np.ones_like(modulation)
    else:
        oxygen_values = _array(oxygen, "oxygen")
        if np.any((oxygen_values < 0) | (oxygen_values > 1)):
            raise ContractError("invalid_oxygen")
        try:
            oxygen_values = np.broadcast_to(oxygen_values, modulation.shape)
        except ValueError as error:
            raise ContractError("oxygen_shape_mismatch") from error
        oxygen_factor = oxygen_proliferation_floor + (1 - oxygen_proliferation_floor) * oxygen_values
        death_factor = 1 + oxygen_death_multiplier * (1 - oxygen_values)
    proliferation = base_proliferation_per_day * context * modulation * oxygen_factor
    death = np.broadcast_to(np.asarray(death_per_day) * death_factor, modulation.shape).copy()
    clearance = np.full(modulation.shape, clearance_per_day, dtype=np.float64)
    rates = np.stack((proliferation, death, clearance), axis=-1)
    return {
        "rates_per_day": rates, "model_form": model_form,
        "rate_units": "day^-1", "activity": activity.copy(), "abundance": abundance.copy(),
        "cell_context": context.copy(), "structure_confidence_used": False,
        "mapping_status": "authored_assumption_not_assay_calibrated",
        "nonidentifiability": "different_activity_abundance_pairs_can_give_the_same_rate",
        "clinical_release": False,
    }


def tissue_derivative(state, rates):
    """Fixed-domain occupancy ODE with all rates expressed per day."""
    state = validate_initial_state(state)
    rates = _array(rates, "tissue_rates")
    if rates.shape != state.shape:
        raise ContractError("tissue_rate_shape_mismatch")
    viable, necrotic, remaining = state.T
    proliferation, death, clearance = rates.T
    birth = proliferation * viable * remaining
    dying = death * viable
    clearing = clearance * necrotic
    return np.stack((birth - dying, dying - clearing, clearing - birth), axis=1)


def integrate_tissue(initial, rates, *, duration, duration_unit="days", dt, dt_unit="days",
                     output_times=None):
    """Fixed-step RK4 with explicit invariant checks and no post-hoc clipping.

    Refinement is required for scenario use. A negative/nonfinite state or simplex
    drift beyond tolerance rejects the integration rather than hiding instability.
    """
    state = validate_initial_state(initial)
    rate_values = _array(rates, "tissue_rates")
    if rate_values.shape != state.shape:
        raise ContractError("tissue_rate_shape_mismatch")
    horizon = time_to_days(duration, duration_unit)
    step = time_to_days(dt, dt_unit)
    if step <= 0:
        raise ContractError("invalid_solver_step")
    if output_times is None:
        output_times = [horizon]
    times = np.asarray(output_times, dtype=np.float64)
    if times.ndim != 1 or not len(times) or np.any(~np.isfinite(times)) or np.any(times < 0):
        raise ContractError("invalid_output_times")
    if np.any(np.diff(times) <= 0) or times[-1] > horizon + 1e-12:
        raise ContractError("invalid_output_times")
    if np.all(rate_values == 0):
        return np.repeat(state[None, :, :], len(times), axis=0)
    trajectories, current, now = [], state.copy(), 0.0
    for target in times:
        while now < target - 1e-12:
            h = min(step, target - now)
            k1 = tissue_derivative(current, rate_values)
            k2_state = current + 0.5 * h * k1
            k2 = tissue_derivative(k2_state, rate_values)
            k3_state = current + 0.5 * h * k2
            k3 = tissue_derivative(k3_state, rate_values)
            k4_state = current + h * k3
            # Validate intermediate states before summation; no clipping is used.
            for intermediate in (k2_state, k3_state, k4_state):
                if not np.isfinite(intermediate).all() or np.any(intermediate < -1e-10):
                    raise ContractError("numerical_invariant_violation", "reduce_solver_step")
            k4 = tissue_derivative(k4_state, rate_values)
            current = current + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
            if (not np.isfinite(current).all() or np.any(current < -1e-10)
                    or not np.allclose(current.sum(axis=1), 1.0, rtol=0, atol=1e-8)):
                raise ContractError("numerical_invariant_violation", "reduce_solver_step")
            now += h
        trajectories.append(current.copy())
    return np.asarray(trajectories)


def paired_perturbation(*, baseline_rates, activity_multiplier=1.0, abundance_multiplier=1.0,
                        context_multiplier=1.0, base_proliferation_per_day,
                        death_per_day, clearance_per_day, model_form, oxygen=None,
                        oxygen_proliferation_floor=0.25, oxygen_death_multiplier=0.5,
                        saturation_scale=1.0):
    """Recompute a paired scenario without changing shared draws or initial state."""
    for value in (activity_multiplier, abundance_multiplier, context_multiplier):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ContractError("invalid_perturbation_multiplier")
    if not isinstance(baseline_rates, dict) or baseline_rates.get("rate_units") != "day^-1":
        raise ContractError("invalid_baseline_rates")
    baseline = _array(baseline_rates.get("rates_per_day"), "baseline_rates")
    if baseline.ndim < 2 or baseline.shape[-1] != 3 or baseline_rates.get("model_form") != model_form:
        raise ContractError("invalid_baseline_rates")
    if baseline_rates.get("mapping_status") != "authored_assumption_not_assay_calibrated":
        raise ContractError("unqualified_baseline_rate_mapping")
    activity = baseline_rates["activity"] * activity_multiplier
    abundance = baseline_rates["abundance"] * abundance_multiplier
    context = baseline_rates["cell_context"] * context_multiplier
    return molecular_rates(
        activity=activity, abundance=abundance, cell_context=context,
        base_proliferation_per_day=base_proliferation_per_day,
        death_per_day=death_per_day, clearance_per_day=clearance_per_day,
        model_form=model_form, oxygen=oxygen,
        oxygen_proliferation_floor=oxygen_proliferation_floor,
        oxygen_death_multiplier=oxygen_death_multiplier, saturation_scale=saturation_scale,
    )
