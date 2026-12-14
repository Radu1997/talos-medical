import numpy as np
import pytest

from onkorag.data.spatial_mri.contract import ContractError
from onkorag.model.protein_tissue_bridge import (
    integrate_tissue, molecular_rates, paired_perturbation, rate_to_per_day, time_to_days,
)


def test_zero_rates_keep_arbitrary_valid_initial_fraction_constant():
    initial = np.array([[0.6, 0.1, 0.3], [0.2, 0.3, 0.5]])
    result = integrate_tissue(initial, np.zeros((2, 3)), duration=30, dt=0.5,
                              output_times=[0, 7.5, 30])
    assert np.array_equal(result, np.repeat(initial[None], 3, axis=0))
    assert np.allclose(result.sum(axis=-1), 1, rtol=0, atol=1e-12)


def test_death_only_matches_analytic_solution_and_refinement():
    initial = np.array([[0.6, 0.1, 0.3]])
    rates = np.array([[0.0, 0.1, 0.0]])
    coarse = integrate_tissue(initial, rates, duration=20, dt=1.0)[-1, 0]
    fine = integrate_tissue(initial, rates, duration=20, dt=0.5)[-1, 0]
    viable = 0.6 * np.exp(-0.1 * 20)
    expected = np.array([viable, 0.1 + 0.6 - viable, 0.3])
    assert np.max(np.abs(coarse - expected)) < 1e-6
    assert np.max(np.abs(fine - expected)) <= np.max(np.abs(coarse - expected))


def test_nonnegative_random_rates_preserve_simplex_and_converge():
    rng = np.random.default_rng(19)
    initial = rng.random((20, 3))
    initial /= initial.sum(axis=1, keepdims=True)
    rates = rng.uniform(0, 0.08, (20, 3))
    coarse = integrate_tissue(initial, rates, duration=10, dt=0.25)[-1]
    fine = integrate_tissue(initial, rates, duration=10, dt=0.125)[-1]
    assert np.all(coarse >= 0) and np.all(fine >= 0)
    assert np.allclose(coarse.sum(axis=1), 1, rtol=0, atol=1e-8)
    assert np.max(np.abs(fine - coarse)) < 1e-5


def test_explicit_time_and_rate_units_do_not_mix_clocks():
    assert time_to_days(86400, "s") == 1
    assert time_to_days(24, "hours") == 1
    assert rate_to_per_day(1, "s^-1") == 86400
    assert rate_to_per_day(2, "hour^-1") == 48
    with pytest.raises(ContractError, match="incompatible_time_units"):
        time_to_days(1, "day^-1")
    with pytest.raises(ContractError, match="incompatible_rate_units"):
        rate_to_per_day(1, "days")


def test_null_functional_perturbation_with_paired_draws_is_exactly_zero():
    kwargs = dict(base_proliferation_per_day=0.08, death_per_day=0.02,
                  clearance_per_day=0.01, model_form="multiplicative_v1")
    baseline = molecular_rates(activity=np.array([0.8, 1.2]), abundance=1.0,
                               cell_context=1.0, **kwargs)
    perturbed = paired_perturbation(baseline_rates=baseline, **kwargs)
    assert np.array_equal(baseline["rates_per_day"], perturbed["rates_per_day"])
    initial = np.array([[0.6, 0.1, 0.3], [0.5, 0.2, 0.3]])
    first = integrate_tissue(initial, baseline["rates_per_day"], duration=30, dt=0.25)
    second = integrate_tissue(initial, perturbed["rates_per_day"], duration=30, dt=0.25)
    assert np.array_equal(first, second)


def test_activity_abundance_nonidentifiability_is_retained():
    baseline = molecular_rates(activity=np.array([1.0, 2.0]), abundance=np.array([2.0, 1.0]),
                               cell_context=1.0, base_proliferation_per_day=0.08,
                               death_per_day=0.02, clearance_per_day=0.01)
    assert baseline["rates_per_day"][0, 0] == baseline["rates_per_day"][1, 0]
    assert baseline["activity"][0] != baseline["activity"][1]
    assert "same_rate" in baseline["nonidentifiability"]
    assert baseline["structure_confidence_used"] is False


def test_instability_is_rejected_not_clipped():
    with pytest.raises(ContractError):
        integrate_tissue(np.array([[0.6, 0.1, 0.3]]), np.array([[1000.0, 0.0, 0.0]]),
                         duration=1, dt=1.0)


def test_structure_confidence_is_not_a_rate_input():
    with pytest.raises(TypeError):
        molecular_rates(activity=1, abundance=1, cell_context=1,
                        base_proliferation_per_day=0.08, death_per_day=0.02,
                        clearance_per_day=0.01, plddt=99)
