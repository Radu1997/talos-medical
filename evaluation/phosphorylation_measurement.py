"""Traceable pHER2(Y1248)/total-HER2 measurement QC and uncertainty.

All contrasts are assay-relative. No site-occupancy, allele-specific activity,
cell-rate, patient, or clinical interpretation is produced. Synthetic fixtures
exercise numerical behavior only and cannot promote real-data readiness.
"""
from __future__ import annotations

import copy
import math
from collections import defaultdict

import numpy as np
from scipy.stats import t as student_t

from onkorag.data.protein_assays.phosphorylation_contract import (
    ENDPOINT, MEASUREMENT_SCHEMA, Q2_PROFILE, Q3_PROFILE,
    parse_observations, q3_linkage_gate,
)
from onkorag.data.spatial_mri.contract import ContractError

BACKGROUND_TOLERANCE = 1e-9
LOADING_TOLERANCE = 1e-9
DEFAULT_BOOTSTRAP_DRAWS = 2000
DEFAULT_BOOTSTRAP_SEED = 20261214


def _finite(value, name, *, positive=False, nonnegative=False):
    if isinstance(value, bool) or not isinstance(value, (int, float, np.number)) or not math.isfinite(value):
        raise ContractError("invalid_measurement_number", name)
    value = float(value)
    if positive and value <= 0 or nonnegative and value < 0:
        raise ContractError("invalid_measurement_number", name)
    return value


def corrected_background(row, *, tolerance=BACKGROUND_TOLERANCE):
    """Independently recompute area-aware background correction once."""
    raw = _finite(row.get("raw_integrated_signal"), "raw_integrated_signal")
    background = _finite(row.get("background_value"), "background_value")
    declared = _finite(row.get("corrected_signal"), "corrected_signal")
    area = _finite(row.get("roi_area"), "roi_area", positive=True)
    formula = row.get("background_formula")
    if formula == "per_pixel":
        subtraction = area * background
        expression = "integrated_signal - roi_area * background_per_pixel"
    elif formula == "integrated":
        subtraction = background
        expression = "integrated_signal - integrated_background"
    else:
        raise ContractError("unknown_background_formula", str(formula))
    expected = raw - subtraction
    allowed = tolerance * max(1.0, abs(expected))
    if abs(declared - expected) > allowed:
        twice = expected - subtraction
        reason = "double_background_subtraction_detected" if abs(declared - twice) <= allowed else "background_recompute_mismatch"
        raise ContractError(reason, f"declared={declared};recomputed={expected}")
    return {
        "corrected_signal": expected,
        "declared_corrected_signal": declared,
        "background_subtraction": subtraction,
        "formula": expression,
        "absolute_tolerance": allowed,
        "double_subtraction_detected": False,
    }


def calibrated_value(row, calibrations, background_corrected=None):
    calibration_id = row.get("detector_calibration_id")
    calibration = calibrations.get(calibration_id)
    if calibration is None:
        raise ContractError("common_response_calibration_missing", str(calibration_id))
    if calibration["analyte"] != row["analyte"] or calibration["input_units"] != row["intensity_units"]:
        raise ContractError("calibration_scope_mismatch", str(calibration_id))
    corrected = corrected_background(row)["corrected_signal"] if background_corrected is None else background_corrected
    return {
        "signal": corrected * calibration["scale_factor"],
        "calibration_id": calibration_id,
        "scale_factor": calibration["scale_factor"],
        "input_units": calibration["input_units"],
        "output_units": calibration["output_units"],
        "response_group": calibration["response_group"],
        "calibration_evidence_id": calibration["evidence_id"],
        "valid_cross_exposure": calibration["valid_cross_exposure"],
    }


def loading_cancelled_ratio(p_signal, h_signal, shared_loading):
    """Show that one shared loading divisor cancels, never applying it twice."""
    p = _finite(p_signal, "p_signal", positive=True)
    h = _finite(h_signal, "h_signal", positive=True)
    loading = _finite(shared_loading, "shared_loading", positive=True)
    normalized_ratio = (p / loading) / (h / loading)
    direct = p / h
    if not math.isclose(normalized_ratio, direct, rel_tol=1e-12, abs_tol=1e-12):
        raise ContractError("loading_cancellation_arithmetic_failed")
    return {
        "ratio": direct,
        "loading_normalized_ratio": normalized_ratio,
        "loading_divisors_applied_to_ratio": 0,
        "independent_loading_error_terms_added": 0,
        "formula": "(P/L)/(H/L) = P/H",
    }


def log_ratio_delta_method(mean_p, mean_h, var_p, var_h, covariance):
    """First-order Var(log P-log H), retaining numerator/denominator covariance."""
    p = _finite(mean_p, "mean_p", positive=True)
    h = _finite(mean_h, "mean_h", positive=True)
    vp = _finite(var_p, "var_p", nonnegative=True)
    vh = _finite(var_h, "var_h", nonnegative=True)
    cov = _finite(covariance, "covariance")
    variance = vp / p**2 + vh / h**2 - 2 * cov / (p * h)
    if variance < -1e-12:
        raise ContractError("non_positive_semidefinite_input_covariance")
    return {
        "ratio": p / h,
        "log_ratio": math.log(p) - math.log(h),
        "log_ratio_variance": max(0.0, variance),
        "method": "first_order_delta_method_natural_log",
        "formula": "Var(P)/E(P)^2 + Var(H)/E(H)^2 - 2*Cov(P,H)/(E(P)*E(H))",
        "near_detection_limit_use": "prohibited",
    }


def joint_delta_covariance(target_variances, reference_variance, target_reference_covariances=None):
    """Covariance of log contrasts that share one uncertain reference mean.

    Off-diagonal target-independent terms retain the shared reference variance;
    they must not be replaced by a diagonal matrix.
    """
    targets = np.asarray(target_variances, dtype=np.float64)
    if targets.ndim != 1 or not len(targets) or not np.isfinite(targets).all() or np.any(targets < 0):
        raise ContractError("invalid_target_variances")
    reference = _finite(reference_variance, "reference_variance", nonnegative=True)
    if target_reference_covariances is None:
        cross = np.zeros(len(targets), dtype=np.float64)
    else:
        cross = np.asarray(target_reference_covariances, dtype=np.float64)
        if cross.shape != targets.shape or not np.isfinite(cross).all():
            raise ContractError("invalid_target_reference_covariances")
    diagonal = targets + reference - 2 * cross
    if np.any(diagonal < -1e-12):
        raise ContractError("invalid_joint_contrast_covariance")
    result = np.full((len(targets), len(targets)), reference, dtype=np.float64)
    np.fill_diagonal(result, np.maximum(0.0, diagonal))
    eigenvalues = np.linalg.eigvalsh(result)
    if eigenvalues.min() < -1e-10:
        raise ContractError("non_positive_semidefinite_joint_covariance")
    return result


def _technical_moments(p_values, h_values):
    p = np.asarray(p_values, dtype=np.float64)
    h = np.asarray(h_values, dtype=np.float64)
    if p.ndim != 1 or p.shape != h.shape or not len(p) or np.any(p <= 0) or np.any(h <= 0):
        raise ContractError("invalid_technical_moments")
    if len(p) < 2:
        return {
            "log_ratio": math.log(float(p.mean())) - math.log(float(h.mean())),
            "log_ratio_variance": None,
            "variance_status": "technical_precision_not_established",
            "technical_pair_count": 1,
            "mean_p": float(p.mean()), "mean_h": float(h.mean()),
        }
    covariance = np.cov(np.stack((p, h)), ddof=1) / len(p)
    moments = log_ratio_delta_method(p.mean(), h.mean(), covariance[0, 0], covariance[1, 1], covariance[0, 1])
    return {
        **moments,
        "mean_p": float(p.mean()), "mean_h": float(h.mean()),
        "mean_covariance_ph": covariance.tolist(),
        "variance_status": "technical_delta_method_diagnostic",
        "technical_pair_count": len(p),
    }


def _descriptive(values):
    values = np.asarray(values, dtype=np.float64)
    if not len(values):
        return None
    return {
        "mean": float(values.mean()),
        "standard_deviation": float(values.std(ddof=1)) if len(values) > 1 else None,
        "minimum": float(values.min()), "maximum": float(values.max()),
        "count": len(values),
    }


def _interval(*, target, kind, level, biological_n, technical_n, control_group, small_sample, **values):
    return {
        "interval_target": target, "interval_kind": kind, "level": level,
        "biological_sample_count": biological_n, "technical_sample_count": technical_n,
        "control_group_identity": control_group, "small_sample_status": small_sample,
        **values,
    }


def _cluster_bootstrap(biological, contrasts, *, draws, seed, level=0.95):
    """Resample batches, retaining nested cultures, technical views and controls."""
    batches = sorted({row["biological_batch_id"] for row in biological.values()})
    by_batch_controls = defaultdict(lambda: defaultdict(list))
    for group in contrasts:
        for control_id in group["control_biological_replicate_ids"]:
            control = biological[control_id]
            by_batch_controls[group["reference_group_id"]][control["biological_batch_id"]].append(control["log_ratio"])
    target_groups = defaultdict(list)
    for group in contrasts:
        target_groups[biological[group["target_biological_replicate_id"]]["biological_batch_id"]].append(group)
    if len(batches) < 2:
        return {"status": "biological_precision_not_established", "draws": 0}
    rng = np.random.default_rng(seed)
    estimates = []
    for _ in range(draws):
        selected = rng.choice(batches, size=len(batches), replace=True)
        counts = {batch: int(np.sum(selected == batch)) for batch in batches}
        draw_deltas = []
        for batch in selected:
            for group in target_groups[batch]:
                target = biological[group["target_biological_replicate_id"]]
                controls = []
                for control_batch, values in by_batch_controls[group["reference_group_id"]].items():
                    for _ in range(counts[control_batch]):
                        controls.extend(values)
                if controls:
                    draw_deltas.append(target["log_ratio"] - float(np.mean(controls)))
        if draw_deltas:
            estimates.append(float(np.mean(draw_deltas)))
    if len(estimates) < draws * 0.95:
        return {"status": "bootstrap_reference_coverage_failed", "draws": len(estimates)}
    alpha = (1 - level) / 2
    return {
        "status": "computed_under_declared_small_sample_assumptions",
        "estimate": float(np.mean([row["delta"] for row in contrasts])),
        "lower": float(np.quantile(estimates, alpha)),
        "upper": float(np.quantile(estimates, 1 - alpha)),
        "successful_draws": len(estimates), "requested_draws": draws, "seed": seed,
        "assumptions": [
            "Biological batches are resampled with replacement as whole clusters.",
            "Cultures, technical views, numerator/denominator and control pairing remain nested.",
            "Shared controls retain their multiplicity and covariance within each draw.",
            "Percentile bootstrap is descriptive with few batches, not proof of calibrated coverage.",
        ],
    }


def _base_pair(p, h, release, calibrations):
    pair = {
        "pair_id": f"{p['observation_id']}::{h['observation_id']}",
        "phospho_observation_id": p["observation_id"], "total_observation_id": h["observation_id"],
        "biological_replicate_id": p["biological_replicate_id"],
        "independent_culture_id": p["independent_culture_id"], "biological_batch_id": p["biological_batch_id"],
        "technical_replicate_id": p["technical_replicate_id"], "lysate_id": p["lysate_id"],
        "aliquot_id": p["aliquot_id"], "clone_id": p["clone_id"], "clone_role": p["clone_role"],
        "cell_context_id": p["cell_context_id"], "time_hours": p["time_hours"],
        "normalization_group_id": p["normalization_group_id"], "issues": [],
        "status": "pending", "endpoint": ENDPOINT,
    }
    corrected = {}
    for label, row in (("phospho", p), ("total", h)):
        try:
            correction = corrected_background(row)
            corrected[label] = correction["corrected_signal"]
            pair[f"{label}_background"] = correction
        except ContractError as error:
            pair["issues"].append(error.reason)
            corrected[label] = None
        if row.get("row_qc_failure"):
            pair["issues"].append(row["row_qc_failure"])
        if row["inclusion_status"] == "excluded":
            pair["issues"].append("observation_excluded:" + row["exclusion_reason"])
        if row["saturation_status"] == "saturated":
            pair["issues"].append(f"{label}_saturated_censored")
        quantification = row.get("quantification_status", "quantifiable")
        if quantification != "quantifiable":
            pair["issues"].append(f"{label}_{quantification}_unquantifiable")
        if corrected[label] is not None and corrected[label] <= 0:
            pair["issues"].append(f"{label}_nonpositive_corrected_signal_unquantifiable")
        loq = row.get("loq_value")
        if loq is not None and corrected[label] is not None and corrected[label] < _finite(loq, "loq_value", nonnegative=True):
            pair["issues"].append(f"{label}_below_loq_unquantifiable")
    if pair["issues"]:
        pair["status"] = "censored" if any("saturated" in issue for issue in pair["issues"]) else "unquantifiable"
        pair["ratio"] = pair["log_ratio"] = pair["fold_change"] = pair["delta"] = None
        return pair
    try:
        p_cal = calibrated_value(p, calibrations, corrected["phospho"])
        h_cal = calibrated_value(h, calibrations, corrected["total"])
        if p_cal["response_group"] != h_cal["response_group"] or p_cal["output_units"] != h_cal["output_units"]:
            raise ContractError("cross_scale_ratio_rejected")
        if (p["blot_id"] != h["blot_id"] or p["exposure_id"] != h["exposure_id"]) and not (
                p_cal["valid_cross_exposure"] and h_cal["valid_cross_exposure"]):
            raise ContractError("cross_exposure_calibration_required")
        pair.update({
            "phospho_calibrated_signal": p_cal["signal"], "total_calibrated_signal": h_cal["signal"],
            "phospho_calibration": p_cal, "total_calibration": h_cal,
            "response_group": p_cal["response_group"], "calibrated_units": p_cal["output_units"],
        })
        if p_cal["signal"] <= 0 or h_cal["signal"] <= 0:
            raise ContractError("nonpositive_calibrated_signal_unquantifiable")
    except ContractError as error:
        pair["issues"].append(error.reason)
        pair["status"] = "unquantifiable"
        pair["ratio"] = pair["log_ratio"] = pair["fold_change"] = pair["delta"] = None
        return pair
    loading_mode = release["normalization"]["loading_control_application"]
    if loading_mode == "applied_once":
        try:
            p_loading = _finite(p.get("loading_control_value"), "phospho_loading", positive=True)
            h_loading = _finite(h.get("loading_control_value"), "total_loading", positive=True)
            if p_loading != h_loading:
                raise ContractError("paired_loading_control_value_mismatch")
            for label, row, corrected_value in (("phospho", p, corrected["phospho"]), ("total", h, corrected["total"])):
                declared = _finite(row.get("loading_normalized_signal"), f"{label}_loading_normalized", positive=True)
                expected = corrected_value / p_loading
                if not math.isclose(declared, expected, rel_tol=LOADING_TOLERANCE, abs_tol=LOADING_TOLERANCE):
                    raise ContractError("double_or_incorrect_loading_normalization", label)
            pair["loading_normalization"] = loading_cancelled_ratio(corrected["phospho"], corrected["total"], p_loading)
        except ContractError as error:
            pair["issues"].append(error.reason)
            pair["status"] = "unquantifiable"
            pair["ratio"] = pair["log_ratio"] = pair["fold_change"] = pair["delta"] = None
            return pair
    pair["ratio"] = p_cal["signal"] / h_cal["signal"]
    pair["log_ratio"] = math.log(p_cal["signal"]) - math.log(h_cal["signal"])
    pair["fold_change"] = pair["delta"] = None
    pair["ratio_interpretation"] = "assay_relative_not_absolute_site_occupancy_or_mutant_specific"
    pair["status"] = "quantifiable"
    return pair


def evaluate_measurements(parsed):
    """Evaluate parsed observations under the frozen release/reference rules."""
    release = parsed["release"]
    observations = parsed["observations"]
    calibrations = parsed["calibrations"]
    pairs = {}
    for p in sorted(observations.values(), key=lambda row: row["observation_id"]):
        if p["analyte"] != "pHER2_Y1248":
            continue
        h = observations[p["paired_lysate_analyte_ids"]["total_HER2"]]
        pair = _base_pair(p, h, release, calibrations)
        pairs[p["observation_id"]] = pair
    global_issues = []
    biological_groups = defaultdict(list)
    for pair in pairs.values():
        biological_groups[pair["biological_replicate_id"]].append(pair)
    biological = {}
    technical_intervals = []
    for biological_id, group in sorted(biological_groups.items()):
        quantifiable = [pair for pair in group if pair["status"] == "quantifiable"]
        first = group[0]
        record = {
            "biological_replicate_id": biological_id,
            "independent_culture_id": first["independent_culture_id"],
            "biological_batch_id": first["biological_batch_id"], "clone_id": first["clone_id"],
            "clone_role": first["clone_role"], "cell_context_id": first["cell_context_id"],
            "technical_pair_ids": [pair["pair_id"] for pair in group],
            "technical_pair_count": len(group), "quantifiable_technical_pair_count": len(quantifiable),
            "biological_sample_count": 1,
            "status": "quantifiable" if len(quantifiable) == len(group) else "unquantifiable",
        }
        if quantifiable and len(quantifiable) == len(group):
            moments = _technical_moments(
                [pair["phospho_calibrated_signal"] for pair in quantifiable],
                [pair["total_calibrated_signal"] for pair in quantifiable],
            )
            record.update(moments)
            record["total_HER2_relative_abundance"] = float(np.mean([
                pair["total_calibrated_signal"] / observations[pair["total_observation_id"]].get("loading_control_value", 1.0)
                for pair in quantifiable
            ]))
            record["total_HER2_abundance_interpretation"] = "assay_relative_signal_not_protein_concentration"
            if moments["log_ratio_variance"] is not None:
                standard_error = math.sqrt(moments["log_ratio_variance"])
                technical_intervals.append(_interval(
                    target=f"log_ratio:{biological_id}", kind="first_order_delta_method_diagnostic",
                    level=0.95, biological_n=1, technical_n=len(group), control_group=None,
                    small_sample="technical_only_not_biological_confidence",
                    estimate=moments["log_ratio"], lower=moments["log_ratio"] - 1.959963984540054 * standard_error,
                    upper=moments["log_ratio"] + 1.959963984540054 * standard_error,
                    assumptions=["Positive quantifiable signals away from detection limits.",
                                 "Technical covariance estimated from paired technical views; not biological variability."],
                ))
        else:
            record.update({"log_ratio": None, "log_ratio_variance": None, "variance_status": "unquantifiable"})
        biological[biological_id] = record
    normalization = release["normalization"]
    groups_by_target = {group["target_biological_replicate_id"]: group for group in normalization["reference_groups"]}
    if len(groups_by_target) != len(normalization["reference_groups"]):
        raise ContractError("duplicate_target_reference_group")
    contrasts = []
    used_controls = set()
    for target_id, group in sorted(groups_by_target.items()):
        target = biological.get(target_id)
        if target is None or target["clone_role"] != "v777l_target":
            global_issues.append("reference_target_missing_or_not_target")
            continue
        control_ids = group["control_biological_replicate_ids"]
        used_controls.update(control_ids)
        context = parsed["contexts"][target["cell_context_id"]]
        identity_blocked = context["identity_status"] in {"unknown", "contradictory"}
        if identity_blocked:
            global_issues.append("target_comparison_identity_blocked:" + target_id)
        for target_pair in biological_groups[target_id]:
            if target_pair["status"] != "quantifiable":
                global_issues.append("target_pair_unquantifiable:" + target_pair["pair_id"])
                continue
            expected_controls = []
            for control_id in control_ids:
                candidates = [pair for pair in biological_groups.get(control_id, [])
                              if pair["technical_replicate_id"] == target_pair["technical_replicate_id"]]
                if len(candidates) != 1:
                    global_issues.append("matched_control_technical_view_missing:" + target_pair["pair_id"])
                    continue
                expected_controls.append(candidates[0])
            expected_ids = sorted(pair["phospho_observation_id"] for pair in expected_controls)
            declared_ids = sorted(observations[target_pair["phospho_observation_id"]]["control_observation_ids"])
            if declared_ids != expected_ids:
                global_issues.append("predefined_reference_rule_mismatch:" + target_pair["pair_id"])
                continue
            if len(expected_controls) != len(control_ids) or any(pair["status"] != "quantifiable" for pair in expected_controls):
                global_issues.append("control_pair_unquantifiable:" + target_pair["pair_id"])
                continue
            if any(pair["response_group"] != target_pair["response_group"] or pair["calibrated_units"] != target_pair["calibrated_units"] for pair in expected_controls):
                global_issues.append("cross_scale_reference_comparison_rejected:" + target_pair["pair_id"])
                continue
            if normalization["strategy"] == "matched_control" and any(pair["biological_batch_id"] != target_pair["biological_batch_id"] for pair in expected_controls):
                global_issues.append("matched_control_batch_mismatch:" + target_pair["pair_id"])
                continue
            if identity_blocked:
                continue
            reference_z = float(np.mean([pair["log_ratio"] for pair in expected_controls]))
            delta = target_pair["log_ratio"] - reference_z
            target_pair["delta"] = delta
            target_pair["fold_change"] = math.exp(delta)
            target_pair["reference_group_id"] = group["reference_group_id"]
            target_pair["control_observation_ids"] = expected_ids
            contrasts.append({
                **group, "pair_id": target_pair["pair_id"], "delta": delta,
                "fold_change": math.exp(delta), "reference_log_ratio_geometric_mean": reference_z,
                "control_clone_ids": [biological[control_id]["clone_id"] for control_id in control_ids],
            })
    for biological_id, record in biological.items():
        if record["clone_role"] == "targeted_wt_control" and biological_id not in used_controls:
            global_issues.append("orphan_control_biological_replicate:" + biological_id)
        if record["clone_role"] == "v777l_target" and biological_id not in groups_by_target:
            global_issues.append("target_reference_group_missing:" + biological_id)
    # An exact duplicate native view under a new observation ID is not new evidence.
    evidence_seen = {}
    for row in observations.values():
        key = (row["source_file_id"], row["image_id"], row["exposure_id"], row["roi_id"], row["analyte"], row["lane_id"])
        if key in evidence_seen:
            global_issues.append("duplicate_native_view_evidence:" + row["observation_id"])
        evidence_seen[key] = row["observation_id"]
    # Shared-reference covariance is retained in the joint technical diagnostic.
    contrast_by_group = defaultdict(list)
    for contrast in contrasts:
        contrast_by_group[contrast["reference_group_id"]].append(contrast)
    joint_covariances = {}
    for group_id, group_contrasts in sorted(contrast_by_group.items()):
        target_variances = []
        for contrast in group_contrasts:
            variance = biological[contrast["target_biological_replicate_id"]]["log_ratio_variance"]
            if variance is None:
                target_variances = []
                break
            target_variances.append(variance)
        control_ids = group_contrasts[0]["control_biological_replicate_ids"]
        control_variances = [biological[control_id]["log_ratio_variance"] for control_id in control_ids]
        if target_variances and all(value is not None for value in control_variances):
            reference_variance = float(np.sum(control_variances) / len(control_variances) ** 2)
            covariance = joint_delta_covariance(target_variances, reference_variance)
            joint_covariances[group_id] = {
                "target_pair_ids": [row["pair_id"] for row in group_contrasts],
                "reference_variance": reference_variance,
                "covariance": covariance.tolist(),
                "shared_reference_off_diagonal_retained": len(group_contrasts) > 1,
                "assumptions": ["Independent control biological units contribute to the reference mean.",
                                "Technical covariance within each P/H pair is retained.",
                                "No independence assumption is made between contrasts sharing the reference."],
            }
    clone_summaries = {}
    for clone_id in sorted({record["clone_id"] for record in biological.values()}):
        records = [record for record in biological.values() if record["clone_id"] == clone_id]
        quantifiable = [record for record in records if record["log_ratio"] is not None]
        clone_summaries[clone_id] = {
            "biological_culture_count": len({record["independent_culture_id"] for record in records}),
            "biological_batch_count": len({record["biological_batch_id"] for record in records}),
            "technical_pair_count": sum(record["technical_pair_count"] for record in records),
            "log_ratio_descriptive": _descriptive([record["log_ratio"] for record in quantifiable]),
            "total_HER2_relative_abundance_descriptive": _descriptive([
                record["total_HER2_relative_abundance"] for record in quantifiable
            ]),
            "abundance_units": "assay_relative_not_concentration",
        }
    target_records = [record for record in biological.values() if record["clone_role"] == "v777l_target"]
    rule = parsed["repeatability"]
    batches = len({record["biological_batch_id"] for record in target_records})
    cultures = len({record["independent_culture_id"] for record in target_records})
    technical_ok = all(record["technical_pair_count"] >= rule["minimum_technical_pairs_per_culture"]
                       and record["log_ratio_variance"] is not None for record in target_records)
    repeatability = (batches >= rule["minimum_independent_batches"]
                     and cultures >= rule["minimum_independent_cultures"] and technical_ok
                     and len(contrasts) > 0)
    pair_issue_count = sum(bool(pair["issues"]) for pair in pairs.values())
    qc_passed = pair_issue_count == 0 and not global_issues and bool(pairs)
    if not qc_passed:
        state = "measurement_qc_failed"
    elif not repeatability:
        state = "biological_repeatability_not_established"
    elif parsed["fixture_mode"]:
        state = "measurement_qc_passed"
    else:
        state = "measurement_qualified_for_declared_context"
    bootstrap = {"status": "biological_precision_not_established", "draws": 0}
    if qc_passed and repeatability and contrasts:
        bootstrap = _cluster_bootstrap(
            biological, contrasts,
            draws=normalization.get("bootstrap_draws", DEFAULT_BOOTSTRAP_DRAWS),
            seed=normalization.get("bootstrap_seed", DEFAULT_BOOTSTRAP_SEED),
        )
    biological_intervals = []
    if contrasts:
        values = np.asarray([row["delta"] for row in contrasts], dtype=np.float64)
        control_identity = sorted({control for row in contrasts for control in row["control_biological_replicate_ids"]})
        if bootstrap.get("successful_draws"):
            biological_intervals.append(_interval(
                target="mean_delta_log_ratio", kind="independent_batch_cluster_bootstrap_percentile",
                level=0.95, biological_n=cultures, technical_n=sum(record["technical_pair_count"] for record in target_records),
                control_group=control_identity,
                small_sample="small_biological_sample_exploratory_interval" if batches < 10 else "declared_batch_rule_met",
                estimate=bootstrap["estimate"], lower=bootstrap["lower"], upper=bootstrap["upper"],
                assumptions=bootstrap["assumptions"], bootstrap_seed=bootstrap["seed"],
                successful_draws=bootstrap["successful_draws"],
            ))
        else:
            biological_intervals.append(_interval(
                target="delta_log_ratio_descriptive_range", kind="descriptive_range_not_confidence_interval",
                level=None, biological_n=cultures, technical_n=sum(record["technical_pair_count"] for record in target_records),
                control_group=control_identity, small_sample="biological_precision_not_established",
                estimate=float(values.mean()), lower=float(values.min()), upper=float(values.max()),
                assumptions=["No biological confidence or predictive interval is inferred from technical replication."],
            ))
    identity_exact = all(context["identity_status"] == "exact" and context["full_sequence_status"] == "complete"
                         for context in parsed["contexts"].values())
    target_comparison_blocked = any(issue.startswith("target_comparison_identity_blocked") for issue in global_issues)
    qualified = state == "measurement_qualified_for_declared_context"
    receipt = {
        "schema_version": MEASUREMENT_SCHEMA, "status": state,
        "endpoint": ENDPOINT, "cell_context": sorted({record["cell_context_id"] for record in target_records}),
        "use_profile": release["use_profile"], "release_id": release["release_id"],
        "measurement_qc_passed": qc_passed, "biological_repeatability_established": repeatability,
        "measurement_qualified": qualified, "scientific_qualification": (
            "qualified_declared_molecular_measurement_only" if qualified else
            "synthetic_software_fixture_only" if parsed["fixture_mode"] else "unqualified"),
        "identity_attribution": {
            "exact_full_sequence_attribution": identity_exact,
            "target_comparison_status": "blocked" if target_comparison_blocked else "declared_material_comparison_only",
            "structure_reuse_authorized": False,
            "mutant_specific_phosphorylation_identified": False,
            "heterozygous_divide_by_two_applied": False,
        },
        "rights": parsed["permissions"],
        "eligible_for_activity_fit": False,
        "eligible_for_future_rights_cleared_calibration_study": qualified and parsed["permissions"]["derivative_model_training"] == "permitted",
        "eligible_for_cell_rate_fit": False,
        "q3_linkage": q3_linkage_gate(release) if release["use_profile"] == Q3_PROFILE else {"status": "not_applicable_q2"},
        "q4_partition_status": "not_created",
        "held_out_evaluation": "not_run",
        "sequence_context_exact": identity_exact,
        "assay_calibrated_component": False,
        "qualified_activity_and_cell_rate_component": False,
        "m1_integration_or_promotion": "not_performed",
        "patient_genotype_verified": False, "ISPY1_transfer": "prohibited",
        "synthetic_fixture": parsed["fixture_mode"], "clinical_release": False,
    }
    qc = {
        "schema_version": MEASUREMENT_SCHEMA, "status": state,
        "pair_count": len(pairs), "quantifiable_pair_count": sum(pair["status"] == "quantifiable" for pair in pairs.values()),
        "pair_issue_count": pair_issue_count, "global_issues": sorted(set(global_issues)),
        "biological_culture_count": len({record["independent_culture_id"] for record in biological.values()}),
        "biological_batch_count": len({record["biological_batch_id"] for record in biological.values()}),
        "technical_pair_count": sum(record["technical_pair_count"] for record in biological.values()),
        "target_biological_batch_count": batches, "target_biological_culture_count": cultures,
        "technical_views_are_biological_replicates": False,
        "missing_lot_observation_ids": [row["observation_id"] for row in observations.values() if row["lot_status"] == "unknown"],
        "reagent_specific_qc_limitations": (
            ["Antibody lot unknown for some observations; lot-specific linearity/specificity cannot be attributed to the catalog alone."]
            if any(row["lot_status"] == "unknown" for row in observations.values()) else []),
        "activation_or_significance_required_for_qc": False,
        "synthetic_fixture": parsed["fixture_mode"], "clinical_release": False,
    }
    uncertainty = {
        "schema_version": MEASUREMENT_SCHEMA,
        "technical_summaries": biological, "biological_summaries": clone_summaries,
        "technical_intervals": technical_intervals, "biological_intervals": biological_intervals,
        "joint_shared_reference_covariance": joint_covariances,
        "bootstrap": bootstrap,
        "biological_precision_status": "established_under_declared_starting_rule" if repeatability else "biological_precision_not_established",
        "interval_calibration": "not_established_on_real_biological_holdout",
        "clinical_release": False,
    }
    normalization_receipt = {
        **copy.deepcopy(normalization), "schema_version": MEASUREMENT_SCHEMA,
        "background_formula": "integrated minus area-scaled per-pixel background OR integrated background, exactly once",
        "ratio_formula": "r_i = calibrated_P_i / calibrated_H_i",
        "log_formula": "z_i = ln(calibrated_P_i) - ln(calibrated_H_i)",
        "contrast_formula": "delta_i = z_i - mean_control_ln_ratio; fold_change_i = exp(delta_i)",
        "ratio_may_exceed_one": True, "absolute_site_occupancy": False,
        "mutant_specific": False, "epsilon_added": False,
        "loading_control_applied_exactly_once_and_cancelled": normalization["loading_control_application"] == "applied_once",
        "clinical_release": False,
    }
    return {
        "status": state, "pairs": pairs, "biological_units": biological,
        "contrasts": contrasts, "measurement_qc": qc,
        "measurement_uncertainty": uncertainty, "normalization_receipt": normalization_receipt,
        "activity_assay_receipt": receipt,
        "scientific_qualification": receipt["scientific_qualification"],
        "eligible_for_activity_fit": False, "eligible_for_cell_rate_fit": False,
        "clinical_release": False,
    }


def qualify_measurements(rows, release, *, release_root=None, fixture_mode=False):
    parsed = parse_observations(rows, release, release_root=release_root, fixture_mode=fixture_mode)
    return evaluate_measurements(parsed)
