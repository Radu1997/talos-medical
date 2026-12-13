"""Dimensioned MRI signal, observation and conservative transport fixtures.

Internal time units are seconds, lengths mm, diffusion mm^2/s, and angles rad.
Analytic agreement is numerical validation, not calibrated tissue biology.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.signal import fftconvolve

from onkorag.data.spatial_mri.contract import ContractError

SCHEMA_VERSION = "talos.spatial-mri.physics.v1"


def time_to_seconds(value, units):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ContractError("invalid_time")
    if units not in {"s", "ms", "min"}:
        raise ContractError("incompatible_time_units")
    return float(value * {"s": 1.0, "ms": 1e-3, "min": 60.0}[units])


def angle_to_radians(value, units):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ContractError("invalid_angle")
    if units not in {"rad", "deg"}:
        raise ContractError("incompatible_angle_units")
    return float(np.deg2rad(value) if units == "deg" else value)


def rate_to_per_second(value, units):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ContractError("invalid_rate")
    if units not in {"s^-1", "min^-1"}:
        raise ContractError("incompatible_rate_units")
    return float(value / 60 if units == "min^-1" else value)


def diffusion_to_mm2_s(value, units):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ContractError("invalid_diffusion_parameter")
    if units not in {"mm^2/s", "m^2/s"}:
        raise ContractError("incompatible_diffusion_units")
    return float(value * 1e6 if units == "m^2/s" else value)


def _relaxation(rho, t1, t2, tr, te):
    values = (rho, t1, t2, tr, te)
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
           for value in values):
        raise ContractError("invalid_relaxation_parameter")
    if rho < 0 or t1 <= 0 or t2 <= 0 or tr <= 0 or te < 0 or tr < te:
        raise ContractError("invalid_pulse_timing")


def spin_echo(rho, t1_s, t2_s, tr_s, te_s):
    """Ideal 90°-TR-180° at TE/2, with inter-repetition transverse spoiling."""
    _relaxation(rho, t1_s, t2_s, tr_s, te_s)
    longitudinal = (1 - 2 * math.exp(-(tr_s - te_s / 2) / t1_s) + math.exp(-tr_s / t1_s))
    return float(rho * longitudinal * math.exp(-te_s / t2_s))


def spin_echo_simplified(rho, t1_s, t2_s, tr_s, te_s):
    """Declared approximation; not the exact repeated spin-echo recovery law."""
    _relaxation(rho, t1_s, t2_s, tr_s, te_s)
    exact = spin_echo(rho, t1_s, t2_s, tr_s, te_s)
    approximate = rho * (1 - math.exp(-tr_s / t1_s)) * math.exp(-te_s / t2_s)
    return {"signal": float(approximate), "exact_signal": exact,
            "absolute_approximation_error": abs(approximate - exact),
            "assumption": "separate_approximation_regime_required"}


def spin_echo_pulse_reference(rho, t1_s, t2_s, tr_s, te_s, *, tolerance=1e-13, max_repetitions=10000):
    """Independent pulse evolution, separating echo signal from longitudinal Mz."""
    _relaxation(rho, t1_s, t2_s, tr_s, te_s)
    mz = 1.0
    converged = False
    for iteration in range(1, max_repetitions + 1):
        previous = mz
        before_excitation = mz
        # Immediately after the ideal 90-degree excitation, longitudinal Mz=0.
        # Its recovery during TE/2 is inverted by the 180-degree refocusing pulse.
        if te_s == 0:
            longitudinal_echo = 0.0
        else:
            before_refocus = 1 - math.exp(-te_s / (2 * t1_s))
            after_refocus = -before_refocus
            longitudinal_echo = 1 - (1 - after_refocus) * math.exp(-te_s / (2 * t1_s))
        # Transverse echo amplitude comes from the pre-excitation longitudinal
        # magnetization; the 180-degree pulse governs subsequent Mz recovery.
        signal = rho * before_excitation * math.exp(-te_s / t2_s)
        mz = 1 + (longitudinal_echo - 1) * math.exp(-(tr_s - te_s) / t1_s)
        if abs(mz - previous) <= tolerance and iteration > 1:
            converged = True
            break
    if not converged:
        raise ContractError("steady_state_not_reached")
    return {"signal": float(signal), "repetitions": iteration, "residual": abs(mz - previous),
            "converged": converged, "spoiling": "complete_inter_repetition_transverse"}


def spoiled_gradient_echo(rho, t1_s, t2star_s, tr_s, te_s, alpha_rad):
    _relaxation(rho, t1_s, t2star_s, tr_s, te_s)
    if not 0 <= alpha_rad <= math.pi / 2:
        raise ContractError("invalid_flip_angle")
    e1 = math.exp(-tr_s / t1_s)
    denominator = 1 - math.cos(alpha_rad) * e1
    return float(rho * math.sin(alpha_rad) * (1 - e1) / denominator * math.exp(-te_s / t2star_s))


def spgr_pulse_reference(rho, t1_s, t2star_s, tr_s, te_s, alpha_rad, *, tolerance=1e-14):
    """Independent steady-state longitudinal recurrence for ideal SPGR."""
    _relaxation(rho, t1_s, t2star_s, tr_s, te_s)
    mz = 1.0
    for iteration in range(1, 10001):
        before = 1 + (mz * math.cos(alpha_rad) - 1) * math.exp(-tr_s / t1_s)
        residual = abs(before - mz)
        mz = before
        if residual < tolerance:
            signal = rho * mz * math.sin(alpha_rad) * math.exp(-te_s / t2star_s)
            return {"signal": float(signal), "repetitions": iteration, "residual": residual, "converged": True}
    raise ContractError("steady_state_not_reached")


def diffusion_signal(s0, b_s_mm2, adc_mm2_s):
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
           for value in (s0, b_s_mm2, adc_mm2_s)) or s0 < 0 or b_s_mm2 < 0 or adc_mm2_s < 0:
        raise ContractError("invalid_diffusion_parameter")
    return float(s0 * math.exp(-b_s_mm2 * adc_mm2_s))


def recover_monoexponential_adc(b_values, signals, *, tolerance=1e-8):
    b = np.asarray(b_values, dtype=np.float64)
    signal = np.asarray(signals, dtype=np.float64)
    if (b.ndim != 1 or signal.shape != b.shape or len(b) < 2 or len(np.unique(b)) < 2
            or not np.isfinite(b).all() or np.any(b < 0) or np.any(signal <= 0) or not np.isfinite(signal).all()):
        raise ContractError("diffusion_not_identifiable")
    slope, intercept = np.polyfit(b, np.log(signal), 1)
    expected = np.exp(intercept + slope * b)
    relative_error = float(np.max(np.abs(expected - signal) / signal))
    return {"adc_mm2_s": float(-slope), "s0": float(np.exp(intercept)),
            "relative_fit_error": relative_error, "model": "conditional_monoexponential",
            "fit_within_engineering_tolerance": relative_error <= tolerance}


def extended_tofts(time_s, cp, ktrans_per_s, ve, vp):
    """Ct=vp*Cp+Ktrans*convolution(Cp,exp(-Ktrans*t/ve)), exact linear-Cp steps."""
    times = np.asarray(time_s, dtype=np.float64)
    concentration = np.asarray(cp, dtype=np.float64)
    if (times.ndim != 1 or concentration.shape != times.shape or len(times) < 1
            or not np.isfinite(times).all() or not np.isfinite(concentration).all()
            or np.any(np.diff(times) <= 0) or times[0] != 0 or np.any(concentration < 0)):
        raise ContractError("invalid_aif")
    values = (ktrans_per_s, ve, vp)
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
           for value in values) or ktrans_per_s < 0 or ve <= 0 or vp < 0 or vp + ve > 1:
        raise ContractError("invalid_tofts_parameters")
    exchange = 0.0
    result = np.zeros(len(times), dtype=np.float64)
    result[0] = vp * concentration[0]
    rate = ktrans_per_s / ve
    for index in range(1, len(times)):
        dt = times[index] - times[index - 1]
        c0, c1 = concentration[index - 1:index + 1]
        if rate == 0:
            decay, f0, f1 = 1.0, dt, dt * dt / 2
        else:
            decay = math.exp(-rate * dt)
            f0 = -math.expm1(-rate * dt) / rate
            f1 = (dt - f0) / rate
        exchange = decay * exchange + c0 * f0 + (c1 - c0) / dt * f1
        result[index] = vp * c1 + ktrans_per_s * exchange
    if len(times) == 1:
        result[0] = vp * concentration[0]
    return result


def quantitative_dce_requirements(metadata):
    required = ("aif", "baseline_t1_s", "relaxivity_per_mm_s", "time_unit", "signal_conversion")
    missing = [field for field in required if not isinstance(metadata, dict) or metadata.get(field) is None]
    return {"quantitative_supported": not missing, "status": "available" if not missing else "unavailable",
            "reasons": ["missing_sequence_metadata"] if missing else [], "missing_fields": missing,
            "ktrans_semantics": "model_dependent_not_universally_pure_permeability"}


def mix_compartment_signals(signals, fractions, *, kernel=None, magnitude=True):
    """Mix complex signals before magnitude, then apply a declared PSF kernel."""
    values = np.asarray(signals)
    fractions = np.asarray(fractions, dtype=np.float64)
    if values.ndim != 2 or fractions.ndim != 1 or len(fractions) != values.shape[0]:
        raise ContractError("invalid_compartment_signals")
    if (not np.isfinite(values).all() or not np.isfinite(fractions).all()
            or np.any(fractions < 0) or not np.isclose(fractions.sum(), 1, atol=1e-9)):
        raise ContractError("invalid_compartment_fractions")
    mixed = np.sum(values * fractions[:, None], axis=0)
    if kernel is not None:
        kernel = np.asarray(kernel)
        if kernel.ndim != 1 or not np.isfinite(kernel).all():
            raise ContractError("invalid_mri_psf")
        mixed = fftconvolve(mixed, kernel, mode="same")
    return {"signal": np.abs(mixed) if magnitude else mixed,
            "complex_before_magnitude": mixed, "magnitude_after_mixing": magnitude,
            "display_resolution_does_not_change_support": True}


def noise_likelihood(kind, sigma):
    if isinstance(sigma, bool) or not isinstance(sigma, (int, float)) or not math.isfinite(sigma) or sigma <= 0:
        raise ContractError("invalid_noise_sigma")
    if kind == "complex_gaussian":
        return {"kind": kind, "real_variance": sigma ** 2, "imag_variance": sigma ** 2,
                "apply_before_magnitude": True}
    if kind == "magnitude_rician":
        return {"kind": kind, "sigma": sigma, "apply_after_complex_reconstruction": True,
                "not_additive_white_png_noise": True}
    raise ContractError("unsupported_noise_likelihood")


def stable_diffusion_step(diffusivity_mm2_s, spacing_mm):
    diffusivity = np.asarray(diffusivity_mm2_s, dtype=np.float64)
    spacing = np.asarray(spacing_mm, dtype=np.float64)
    if diffusivity.ndim == 0:
        diffusivity = np.repeat(diffusivity, 3)
    if diffusivity.shape != (3,) or spacing.shape != (3,) or (np.any(diffusivity < 0) or not np.any(diffusivity > 0)) or np.any(spacing <= 0):
        raise ContractError("invalid_diffusion_grid")
    return float(1 / (2 * np.sum(diffusivity / spacing ** 2)))


def diffuse_anisotropic(concentration, diffusivity_mm2_s, spacing_mm, dt_s, *, steps=1):
    """Cell-centered finite-volume diffusion with zero flux on all six faces."""
    values = np.asarray(concentration, dtype=np.float64)
    if values.ndim != 3 or not np.isfinite(values).all() or np.any(values < 0):
        raise ContractError("invalid_transport_concentration")
    diffusivity = np.asarray(diffusivity_mm2_s, dtype=np.float64)
    if diffusivity.ndim == 0:
        diffusivity = np.repeat(diffusivity, 3)
    spacing = np.asarray(spacing_mm, dtype=np.float64)
    if (np.any(diffusivity < 0) or not np.any(diffusivity > 0)) or diffusivity.shape != (3,) or spacing.shape != (3,) or np.any(spacing <= 0):
        raise ContractError("invalid_diffusion_grid")
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1 or dt_s <= 0:
        raise ContractError("invalid_transport_step")
    stability = stable_diffusion_step(diffusivity, spacing)
    if dt_s > stability:
        raise ContractError("unstable_transport_step")
    initial_mass = float(values.sum() * np.prod(spacing))
    for _ in range(steps):
        updated = values.copy()
        for axis in range(3):
            coefficient = dt_s * diffusivity[axis] / spacing[axis] ** 2
            left = [slice(None)] * 3
            right = [slice(None)] * 3
            left[axis], right[axis] = slice(0, -1), slice(1, None)
            flux = coefficient * (values[tuple(right)] - values[tuple(left)])
            updated[tuple(left)] += flux
            updated[tuple(right)] -= flux
        values = updated
        if np.any(values < -1e-12) or not np.isfinite(values).all():
            raise ContractError("transport_positivity_failure")
    values = np.maximum(values, 0)
    return {"concentration": values, "dt_s": dt_s, "steps": steps, "stable_dt_s": stability,
            "initial_mass_mm3_units": initial_mass, "final_mass_mm3_units": float(values.sum() * np.prod(spacing)),
            "external_mass_mm3_units": float((values.sum() * np.prod(spacing)) - initial_mass),
            "boundary": "zero_flux_all_faces", "transient": True}


def diffusion_grid_convergence(*, sizes=(8, 16), diffusivity_mm2_s=1.0, final_time_s=1e-4):
    """Compare no-flux cosine mode against its continuous analytic decay."""
    reports = []
    for size in sizes:
        dx = 1.0 / size
        centers = (np.arange(size) + 0.5) * dx
        initial = (1 + 0.5 * np.cos(np.pi * centers))[None, None, :] * np.ones((size, size, 1))
        dt = dx ** 4 / (4 * diffusivity_mm2_s)
        steps = math.ceil(final_time_s / dt)
        dt = final_time_s / steps
        solved = diffuse_anisotropic(initial, [0, 0, diffusivity_mm2_s], [1, 1, dx], dt, steps=steps)
        exact = 1 + (initial - 1) * math.exp(-diffusivity_mm2_s * math.pi ** 2 * final_time_s)
        error = float(np.max(np.abs(solved["concentration"] - exact)))
        reports.append({"size": size, "dx_mm": dx, "dt_s": dt, "steps": steps,
                        "max_abs_error": error, "mass_balance": solved["external_mass_mm3_units"]})
    if len(reports) > 1:
        for index in range(1, len(reports)):
            reports[index]["error_ratio_to_previous"] = reports[index - 1]["max_abs_error"] / max(
                reports[index]["max_abs_error"], 1e-300)
    return {"expected_spatial_order": 2, "reports": reports, "boundary": "zero_flux"}


def spin_echo_gradient_reference(rho, t1_s, t2_s, tr_s, te_s):
    """Analytic derivatives with respect to rho, T1, T2, TR and TE."""
    signal = spin_echo(rho, t1_s, t2_s, tr_s, te_s)
    e_half = math.exp(-(tr_s - te_s / 2) / t1_s)
    e_tr = math.exp(-tr_s / t1_s)
    e_te = math.exp(-te_s / t2_s)
    longitudinal = 1 - 2 * e_half + e_tr
    return np.array([
        longitudinal * e_te,
        rho * e_te * (-2 * e_half * (tr_s - te_s / 2) + e_tr * tr_s) / t1_s ** 2,
        signal * te_s / t2_s ** 2,
        rho * e_te * (2 * e_half - e_tr) / t1_s,
        rho * e_te * (-e_half / t1_s - longitudinal / t2_s),
    ])


def finite_difference_gradient(function, parameters, *, relative_step=1e-5):
    parameters = np.asarray(parameters, dtype=np.float64)
    gradient = np.zeros_like(parameters)
    for index in range(len(parameters)):
        step = relative_step * max(abs(parameters[index]), 1e-3)
        upper, lower = parameters.copy(), parameters.copy()
        upper[index] += step
        lower[index] -= step
        gradient[index] = (function(*upper) - function(*lower)) / (2 * step)
    return gradient


def spin_echo_autodiff(rho, t1_s, t2_s, tr_s, te_s):
    """Torch autodiff without substituting finite differences for the test."""
    try:
        import torch
    except ImportError as error:
        raise ContractError("autodiff_unavailable") from error
    values = [torch.tensor(float(value), dtype=torch.float64, requires_grad=True)
              for value in (rho, t1_s, t2_s, tr_s, te_s)]
    density, t1, t2, tr, te = values
    signal = density * (1 - 2 * torch.exp(-(tr - te / 2) / t1) + torch.exp(-tr / t1)) * torch.exp(-te / t2)
    gradient = torch.autograd.grad(signal, values)
    return {"signal": float(signal.detach()), "gradient": np.asarray([float(value) for value in gradient])}


def identifiability_report(candidates, *, signal_tolerance=1e-8):
    """Retain multiple molecular states when their acquisition signals coincide."""
    if not isinstance(candidates, list) or not candidates:
        raise ContractError("empty_identifiability_candidates")
    reference = np.asarray(candidates[0]["signal"], dtype=np.float64)
    matches = []
    for candidate in candidates:
        signal = np.asarray(candidate["signal"], dtype=np.float64)
        if signal.shape != reference.shape or not np.isfinite(signal).all():
            raise ContractError("invalid_identifiability_signal")
        if np.max(np.abs(signal - reference), initial=0) <= signal_tolerance:
            matches.append(candidate["state_id"])
    identifiable = len(matches) == 1
    return {"status": "identifiable_fixture" if identifiable else "nonidentifiable",
            "compatible_state_ids": matches, "unique_molecular_estimate": None if not identifiable else matches[0],
            "prior_only_narrow_map_allowed": False, "biological_identifiability": "not_established",
            "clinical_release": False}


def acquisition_support(metadata):
    """Classify acquisition without upgrading magnitude PNGs to raw-data evidence."""
    if not isinstance(metadata, dict) or metadata.get("kind") not in {
            "raw_complex_kspace", "reconstructed_magnitude", "multicontrast_quantitative", "dwi", "dce"}:
        raise ContractError("missing_sequence_metadata")
    kind = metadata["kind"]
    missing = []
    if kind in {"dwi", "dce", "multicontrast_quantitative"} and metadata.get("sequence_parameters") is None:
        missing.append("sequence_parameters")
    if kind == "dwi" and metadata.get("b_values_s_mm2") is None:
        missing.append("b_values_s_mm2")
    if kind == "dce":
        missing.extend(quantitative_dce_requirements(metadata)["missing_fields"])
    return {"kind": kind, "quantitative_supported": not missing,
            "raw_data_consistency_supported": kind == "raw_complex_kspace",
            "missing_fields": list(dict.fromkeys(missing)), "status": "available" if not missing else "descriptive_only"}


def physical_validation_decision(*, acquisition_matched_measurements=False, independent_holdout=False,
                                 error_budget_met=False):
    passed = all((acquisition_matched_measurements, independent_holdout, error_budget_met))
    return {"status": "passed" if passed else "blocked", "physical_validation_pass": passed,
            "reasons": [] if passed else ["acquisition_matched_independent_measurements_required"],
            "clinical_release": False}
