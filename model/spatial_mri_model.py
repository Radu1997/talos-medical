"""Gated probabilistic baselines and inference contracts; no training entry point.

Small synthetic baselines can test posterior and ablation mechanics. They do not
establish patient-level utility, teacher value or biological generalization.
"""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy.stats import beta

from onkorag.data.spatial_mri.contract import ContractError, sha256_json
from onkorag.data.spatial_mri.splits import fit_expression_normalizer
from onkorag.evaluation.spatial_mri_protocol import patient_bootstrap
from onkorag.integrations.spatial_alphagenome import training_permission
from onkorag.model.spatial_alleles import fraction_posterior

SCHEMA_VERSION = "talos.spatial-mri.inference.v1"
MODES = {"registered_measurement", "conditional_inference", "mri_genotype_inference", "simulation"}
PROHIBITED_FEATURES = {"patient_id", "target_spatial_assay", "target_count_coverage", "future_treatment_outcome",
                       "withheld_label_segmentation", "rna_alt_fraction"}


def freeze_model_config(config, *, execution_authorized=False):
    config = copy.deepcopy(config)
    required = ("model_id", "mode", "patient_split_sha256", "allowed_inputs", "seed", "calibration")
    missing = [field for field in required if field not in config]
    if missing:
        raise ContractError("incomplete_model_config", ",".join(missing))
    if config["mode"] not in MODES:
        raise ContractError("unsupported_inference_mode")
    if PROHIBITED_FEATURES & set(config["allowed_inputs"]):
        raise ContractError("target_conditioning_leakage")
    if config["mode"] == "mri_genotype_inference" and config.get("target_st_available") is True:
        raise ContractError("target_conditioning_leakage")
    if config.get("training_requested") is True and not execution_authorized:
        raise ContractError("training_not_authorized")
    config.update({"schema_version": SCHEMA_VERSION, "training_status": "not_run",
                   "clinical_release": False, "real_biological_validation": "not_run"})
    config["config_sha256"] = sha256_json(config)
    return config


def training_only_features(records, held_out_patient_ids):
    """Remove held-out patients before fitting any normalization or context."""
    if not isinstance(records, list) or not records:
        raise ContractError("empty_cohort")
    held_out = set(held_out_patient_ids)
    training = [row for row in records if row["patient_id"] not in held_out]
    if not training:
        raise ContractError("insufficient_paired_patients")
    for row in training:
        if PROHIBITED_FEATURES & set(row.get("features", {})):
            raise ContractError("prohibited_inference_feature")
    normalizer = fit_expression_normalizer(training, {row["record_id"]: "train" for row in training})
    return {
        "normalizer": normalizer, "training_patient_ids": sorted({row["patient_id"] for row in training}),
        "held_out_patient_ids": sorted(held_out), "held_out_removed_before_preprocessing": True,
        "context_fit_split": "train", "clinical_release": False,
    }


def fit_population_baseline(patient_fractions, *, origin="synthetic"):
    """Moment baseline over independent patients, not millions of correlated spots."""
    if origin not in {"synthetic", "measured"}:
        raise ContractError("invalid_baseline_origin")
    if not isinstance(patient_fractions, dict) or not patient_fractions:
        raise ContractError("insufficient_paired_patients")
    values = np.asarray(list(patient_fractions.values()), dtype=np.float64)
    if not np.isfinite(values).all() or np.any((values < 0) | (values > 1)):
        raise ContractError("invalid_patient_fraction")
    mean = float(values.mean())
    variance = float(values.var(ddof=1)) if len(values) > 1 else mean * (1 - mean) / 2
    maximum = mean * (1 - mean)
    if variance >= maximum and 0 < mean < 1:
        variance = maximum * 0.999
    concentration = max(mean * (1 - mean) / max(variance, 1e-12) - 1, 1e-6)
    a, b = max(mean * concentration, 1e-6), max((1 - mean) * concentration, 1e-6)
    return {
        "schema_version": SCHEMA_VERSION, "status": "prior_only", "origin": origin,
        "estimate": mean, "shape_a": a, "shape_b": b, "patient_count": len(values),
        "credible_interval": [float(beta.ppf(0.05, a, b)), float(beta.ppf(0.95, a, b))],
        "interval_target": "latent_population_fraction", "measurement_status": "unavailable",
        "prediction_status": "prior_only", "fitted_unit": "patient", "clinical_release": False,
    }


def mode_gate(mode, *, qualified_model=None, scientific_decision=None, acquisition_supported=False):
    """Disable learned modes until both a fitted artifact and scientific gate exist."""
    if mode not in MODES:
        raise ContractError("unsupported_inference_mode")
    if mode == "simulation":
        return {"enabled": True, "mode": mode, "origin": "synthetic", "real_claim": False}
    if not qualified_model:
        return {"enabled": False, "mode": mode, "reason": "model_unavailable", "estimate": None}
    if qualified_model.get("training_status") != "completed":
        return {"enabled": False, "mode": mode, "reason": "model_unavailable", "estimate": None}
    if not acquisition_supported:
        return {"enabled": False, "mode": mode, "reason": "out_of_domain", "estimate": None}
    if not scientific_decision or scientific_decision.get("status") != "passed":
        return {"enabled": False, "mode": mode,
                "reason": (scientific_decision or {}).get("reasons", ["insufficient_paired_patients"])[0],
                "estimate": None}
    return {"enabled": True, "mode": mode, "reason": None,
            "model_sha256": qualified_model.get("model_sha256")}


def teacher_feature_gate(teacher_artifacts, *, required=()):
    """Only permitted features enter learning; missing teachers retain a mask/reason."""
    if not isinstance(teacher_artifacts, dict):
        raise ContractError("invalid_teacher_artifacts")
    features = {}
    missing = []
    for name in sorted(set(teacher_artifacts) | set(required)):
        artifact = teacher_artifacts.get(name)
        if artifact is None or artifact.get("status") == "unavailable":
            missing.append({"teacher": name, "reason": "model_unavailable", "value": None})
            continue
        if artifact.get("training_permission") is not None and not artifact["training_permission"].get("training_allowed", False):
            missing.append({"teacher": name, "reason": "rights_not_established", "value": None})
            continue
        values = artifact.get("features")
        if not isinstance(values, list) or not all(isinstance(value, (int, float)) and not isinstance(value, bool)
                                                    and math.isfinite(value) for value in values):
            missing.append({"teacher": name, "reason": "unsupported_context", "value": None})
            continue
        features[name] = {"values": values, "origin": "predicted", "presence_mask": True,
                          "cache_key": artifact.get("cache_key")}
    return {
        "features": features, "missing": missing, "baseline_available": True,
        "required_teacher_missing": sorted(set(required) - set(features)),
        "missing_teacher_is_neutral_measurement": False, "teacher_learning_complete": False,
        "clinical_release": False,
    }


def grid_fraction_posterior(alt, ref, *, grid_points=4001, level=0.9):
    """A tractable grid approximation compared against the exact beta baseline."""
    if isinstance(grid_points, bool) or not isinstance(grid_points, int) or grid_points < 1001:
        raise ContractError("invalid_posterior_grid")
    exact = fraction_posterior(alt, ref, level=level)
    if exact["status"] != "available":
        return exact
    grid = np.linspace(0, 1, grid_points)
    density = beta.pdf(grid, exact["shape_a"], exact["shape_b"])
    density[~np.isfinite(density)] = 0
    area = np.trapezoid(density, grid)
    if area <= 0:
        raise ContractError("posterior_grid_underflow")
    density /= area
    cdf = np.concatenate([[0], np.cumsum((density[1:] + density[:-1]) * np.diff(grid) / 2)])
    cdf /= cdf[-1]
    mean = float(np.trapezoid(grid * density, grid))
    variance = float(np.trapezoid((grid - mean) ** 2 * density, grid))
    alpha = (1 - level) / 2
    interval = [float(np.interp(alpha, cdf, grid)), float(np.interp(1 - alpha, cdf, grid))]
    return {**exact, "approximation": "normalized_trapezoid_grid_v1", "grid_points": grid_points,
            "estimate": mean, "posterior_mean": mean, "variance": variance, "credible_interval": interval,
            "exact_mean": exact["estimate"], "exact_credible_interval": exact["credible_interval"]}


def mixture_prediction(transform_draws, *, level=0.9):
    """Integrate registration alternatives instead of selecting a favorable warp."""
    if not isinstance(transform_draws, list) or len(transform_draws) < 2:
        raise ContractError("transform_ensemble_required")
    samples = []
    for row in transform_draws:
        if not isinstance(row, dict) or not isinstance(row.get("draws"), list) or not row["draws"]:
            raise ContractError("invalid_transform_prediction")
        values = np.asarray(row["draws"], dtype=np.float64)
        if not np.isfinite(values).all() or np.any((values < 0) | (values > 1)):
            raise ContractError("invalid_transform_prediction")
        samples.extend(values.tolist())
    samples = np.asarray(samples)
    return {"estimate": float(samples.mean()),
            "credible_interval": np.quantile(samples, [(1 - level) / 2, 1 - (1 - level) / 2]).tolist(),
            "transform_samples": len(transform_draws), "posterior_draws": len(samples),
            "favorable_transform_selected": False}


def selective_prediction(prediction, *, min_callable_fraction, acquisition_supported):
    if not 0 <= min_callable_fraction <= 1:
        raise ContractError("invalid_callability_threshold")
    if not acquisition_supported:
        return {"status": "unavailable", "reason": "out_of_domain", "estimate": None, "abstain": True}
    coverage = prediction.get("callable_fraction", 0)
    if coverage < min_callable_fraction:
        return {"status": "unavailable", "reason": "no_allele_coverage", "estimate": None,
                "callable_fraction": coverage, "abstain": True}
    return {**prediction, "status": "available", "abstain": False, "callable_fraction": coverage}


def ablation_report(arms, *, baseline="sequence_only", iterations=500):
    """Compare every arm on identical patients/support, retaining failed controls."""
    required = {"no_teacher", "boltz_only", "alphagenome_only", "combined",
                "shuffled_teacher", "missingness_only", "sequence_only"}
    if not isinstance(arms, dict) or not required <= set(arms) or baseline not in arms:
        raise ContractError("incomplete_teacher_ablations")
    patients = set(arms[baseline].get("patient_metrics", {}))
    if not patients:
        raise ContractError("insufficient_paired_patients")
    support = arms[baseline].get("target_support_sha256")
    for name, arm in arms.items():
        if set(arm.get("patient_metrics", {})) != patients or arm.get("target_support_sha256") != support:
            raise ContractError("ablation_target_mismatch", name)
    result = {}
    for name in sorted(required):
        values = arms[name]["patient_metrics"]
        differences = {patient: arms[baseline]["patient_metrics"][patient] - values[patient] for patient in patients}
        result[name] = patient_bootstrap(differences, iterations=iterations)
    unexpected = result["shuffled_teacher"]["ci_lower"] > 0
    return {
        "arms": result, "baseline": baseline, "identical_patients": len(patients),
        "unexpected_shuffled_gain_requires_investigation": unexpected,
        "teacher_self_agreement_is_not_validation": True,
        "learned_utility": "not_established_without_frozen_external_gate",
        "biological_validation_pass": False, "clinical_release": False,
    }


def map_artifact(*, estimate, interval, support, coverage, evidence_class, mode,
                 variant_id, frame, effective_resolution_mm, interval_target, affine,
                 input_hashes, native_support="section_spots"):
    """Construct a typed map; unavailable regions remain null and distinguishable."""
    values = list(estimate)
    intervals = list(interval)
    availability = list(support)
    if not len(values) == len(intervals) == len(availability) == len(coverage):
        raise ContractError("map_support_mismatch")
    if mode not in MODES or interval_target not in {"latent_allele_fraction", "future_assay_observation"}:
        raise ContractError("invalid_map_contract")
    if evidence_class not in {"measured", "inferred", "prior_only", "synthetic"}:
        raise ContractError("invalid_evidence_class")
    result = {
        "schema_version": SCHEMA_VERSION, "endpoint": "rna_alt_fraction", "variant_id": variant_id,
        "units": "alt_eligible_molecules_per_eligible_molecule", "mode": mode,
        "estimate": values, "credible_interval": intervals, "available": availability,
        "coverage": list(coverage), "evidence_class": evidence_class,
        "measurement_status": "measured" if evidence_class == "measured" else "unavailable",
        "prediction_status": "not_applicable" if evidence_class == "measured" else "predicted_unvalidated",
        "native_support": native_support, "effective_resolution_mm": list(effective_resolution_mm),
        "frame": frame, "affine": affine, "interval_target": interval_target, "interval_level": 0.9,
        "input_hashes": copy.deepcopy(input_hashes), "clinical_release": False,
    }
    result["map_sha256"] = sha256_json(result)
    result["support_sha256"] = sha256_json({"support": availability, "coverage": list(coverage)})
    result["estimate_sha256"] = sha256_json(values)
    result["interval_sha256"] = sha256_json(intervals)
    return result
