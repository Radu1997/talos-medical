"""Frozen evaluation protocol and scientific promotion decisions for spatial MRI."""
from __future__ import annotations

import copy
import math

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError, freeze_manifest, sha256_json

PROTOCOL_SCHEMA = "talos.spatial-mri.evaluation-protocol.v1"
CLAIMS = {"registered_measurement", "conditional_inference", "mri_genotype_inference"}


def freeze_protocol(protocol):
    protocol = copy.deepcopy(protocol)
    protocol.pop("protocol_sha256", None)
    required = (
        "protocol_id", "endpoint", "variant_ids", "population", "acquisition",
        "reporting_resolution_mm", "inference_mode", "inference_inputs", "primary_metric",
        "interval_target", "nominal_interval", "abstention_policy", "minimum_useful_improvement",
        "reference_assay_model", "teacher_training_overlap", "unsupported_claims",
    )
    missing = [field for field in required if field not in protocol]
    if missing:
        raise ContractError("incomplete_evaluation_protocol", ",".join(missing))
    if protocol["endpoint"] != "rna_alt_fraction" or protocol["inference_mode"] not in CLAIMS | {"simulation"}:
        raise ContractError("unsupported_evaluation_endpoint")
    variants = protocol["variant_ids"]
    blocked_empty = (variants == [] and protocol.get("status") == "blocked"
                     and isinstance(protocol.get("reasons"), list)
                     and "insufficient_paired_patients" in protocol["reasons"])
    if (not isinstance(variants, list) or (not variants and not blocked_empty)
            or not all(isinstance(value, str) and value for value in variants)):
        raise ContractError("variant_ascertainment_required")
    if (not isinstance(protocol["inference_inputs"], list)
            or not all(isinstance(value, str) and value for value in protocol["inference_inputs"])):
        raise ContractError("invalid_inference_inputs")
    if (protocol["inference_mode"] == "mri_genotype_inference"
            and set(protocol["inference_inputs"]) & {"target_spatial_assay", "spatial_transcriptomics", "rna_alt_fraction"}):
        raise ContractError("target_conditioning_leakage")
    if not isinstance(protocol["reference_assay_model"], dict):
        raise ContractError("reference_assay_model_required")
    if not isinstance(protocol["teacher_training_overlap"], str) or not protocol["teacher_training_overlap"]:
        raise ContractError("teacher_training_overlap_disclosure_required")
    if not isinstance(protocol["unsupported_claims"], list):
        raise ContractError("unsupported_claims_required")
    resolution = protocol["reporting_resolution_mm"]
    if (isinstance(resolution, (list, tuple)) and len(resolution) == 3
            and all(isinstance(value, (int, float)) and not isinstance(value, bool)
                    and math.isfinite(value) and value > 0 for value in resolution)):
        pass
    else:
        raise ContractError("invalid_reporting_resolution")
    level = protocol["nominal_interval"]
    if isinstance(level, bool) or not isinstance(level, (int, float)) or not 0 < level < 1:
        raise ContractError("invalid_interval_level")
    if protocol["interval_target"] not in {"latent_allele_fraction", "future_assay_observation"}:
        raise ContractError("invalid_interval_target")
    improvement = protocol["minimum_useful_improvement"]
    if isinstance(improvement, bool) or not isinstance(improvement, (int, float)) or not math.isfinite(improvement):
        raise ContractError("invalid_improvement_threshold")
    protocol.update({
        "schema_version": PROTOCOL_SCHEMA, "variant_ids": sorted(protocol["variant_ids"]),
        "inference_inputs": sorted(protocol["inference_inputs"]), "clinical_release": False,
    })
    protocol["protocol_sha256"] = sha256_json(protocol)
    return protocol


def patient_bootstrap(patient_values, *, iterations=2000, seed=20261213, level=0.95):
    """Percentile bootstrap over independent patients, never spots or visits."""
    if not isinstance(patient_values, dict) or len(patient_values) < 2:
        raise ContractError("insufficient_paired_patients")
    names = sorted(patient_values)
    values = np.asarray([patient_values[name] for name in names], dtype=np.float64)
    if values.ndim != 1 or not np.isfinite(values).all():
        raise ContractError("invalid_patient_metric")
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations < 100:
        raise ContractError("invalid_bootstrap_iterations")
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(values), size=(iterations, len(values)))
    estimates = values[draws].mean(axis=1)
    alpha = (1 - level) / 2
    return {
        "unit": "patient", "patients": len(values), "patient_ids": names,
        "estimate": float(values.mean()), "interval_level": level,
        "ci_lower": float(np.quantile(estimates, alpha)),
        "ci_upper": float(np.quantile(estimates, 1 - alpha)),
        "iterations": iterations, "seed": seed,
    }


def evaluate_gate_design(result):
    """Reject vacuous accuracy claims and target-support mismatches."""
    result = result if isinstance(result, dict) else {}
    if result.get("eligible_patients", 0) < 1:
        return {"status": "blocked", "reason": "insufficient_paired_patients"}
    if result.get("target_support_sha256") != result.get("evaluation_support_sha256"):
        return {"status": "failed", "reason": "target_support_mismatch"}
    if result.get("evaluated_regions", 0) < 1 or result.get("abstained_fraction") == 1:
        return {"status": "failed", "reason": "no_evaluated_regions"}
    if result.get("all_intervals_unbounded") is True:
        return {"status": "failed", "reason": "vacuous_interval_coverage"}
    return {"status": "evaluable", "reason": None}


def promotion_decision(claim, evidence):
    """Return pass/fail/blocked/inconclusive without collapsing evidence layers."""
    if claim not in CLAIMS:
        raise ContractError("unsupported_claim")
    evidence = evidence if isinstance(evidence, dict) else {}
    if evidence.get("eligible_patients", 0) < 1:
        return {"claim": claim, "status": "blocked", "reasons": ["insufficient_paired_patients"],
                "biological_validation_pass": False, "clinical_release": False}
    required = ("software_pass", "numerics_pass", "independent_registration_pass", "independent_molecular_pass")
    failed = [name for name in required if evidence.get(name) is False]
    if failed:
        return {"claim": claim, "status": "failed", "reasons": failed,
                "biological_validation_pass": False, "clinical_release": False}
    missing = [name for name in required if evidence.get(name) is not True]
    if missing:
        return {"claim": claim, "status": "blocked", "reasons": missing,
                "biological_validation_pass": False, "clinical_release": False}
    design = evaluate_gate_design(evidence)
    if design["status"] != "evaluable":
        return {"claim": claim, "status": design["status"], "reasons": [design["reason"]],
                "biological_validation_pass": False, "clinical_release": False}
    if claim == "registered_measurement":
        return {"claim": claim, "status": "passed", "reasons": [],
                "biological_validation_pass": True, "clinical_release": False}
    if evidence.get("calibration_pass") is not True:
        return {"claim": claim, "status": "failed", "reasons": ["calibration_pass"],
                "biological_validation_pass": False, "clinical_release": False}
    ci = evidence.get("improvement_ci")
    if (not isinstance(ci, (list, tuple)) or len(ci) != 2
            or not all(isinstance(value, (int, float)) and not isinstance(value, bool)
                       and math.isfinite(value) for value in ci)):
        return {"claim": claim, "status": "inconclusive", "reasons": ["patient_clustered_interval_required"],
                "biological_validation_pass": False, "clinical_release": False}
    threshold = evidence.get("minimum_useful_improvement")
    if (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
            or not math.isfinite(threshold)):
        raise ContractError("invalid_improvement_threshold")
    if ci[0] > threshold and evidence.get("external_acquisition_pass") is True:
        return {"claim": claim, "status": "passed", "reasons": [],
                "biological_validation_pass": True, "clinical_release": False}
    improvement_met = ci[0] > threshold
    status = "failed" if ci[1] <= threshold else "inconclusive"
    reasons = [] if improvement_met else ["minimum_useful_improvement_not_met"]
    if evidence.get("external_acquisition_pass") is not True:
        reasons.append("external_acquisition_pass")
    return {"claim": claim, "status": status, "reasons": reasons,
            "biological_validation_pass": False, "clinical_release": False}


def layered_validation_report(claim, layers):
    """Keep generator-internal, transfer and real matched evidence separate."""
    required = {"shared_generator_synthetic", "different_generator_synthetic", "real_matched_holdout"}
    if not isinstance(layers, dict) or set(layers) != required:
        raise ContractError("incomplete_validation_layers")
    synthetic = {name: copy.deepcopy(layers[name]) for name in sorted(required - {"real_matched_holdout"})}
    for result in synthetic.values():
        result["biological_validation_pass"] = False
        result["promotes_real_claim"] = False
    real = layers["real_matched_holdout"]
    return {
        "claim": claim, "synthetic_layers": synthetic,
        "real_decision": promotion_decision(claim, real),
        "biological_validation": "not_run" if real.get("eligible_patients", 0) == 0 else "evaluated",
        "clinical_release": False,
    }


def reference_fraction_posterior(alt, ref, *, prior_concentration=1.0, level=0.9):
    """Beta posterior for latent fraction; observed alt/total is not exact truth."""
    from scipy.stats import beta

    if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in (alt, ref)):
        raise ContractError("invalid_allele_counts")
    if alt + ref == 0:
        return {"status": "unavailable", "reason": "no_allele_coverage", "estimate": None}
    if (isinstance(prior_concentration, bool) or not isinstance(prior_concentration, (int, float))
            or not math.isfinite(prior_concentration) or prior_concentration <= 0):
        raise ContractError("invalid_prior_concentration")
    if not 0 < level < 1:
        raise ContractError("invalid_interval_level")
    shape_a, shape_b = alt + prior_concentration / 2, ref + prior_concentration / 2
    alpha = (1 - level) / 2
    return {
        "status": "available", "reason": None, "interval_target": "latent_allele_fraction",
        "estimate": float(shape_a / (shape_a + shape_b)),
        "credible_interval": [float(beta.ppf(alpha, shape_a, shape_b)),
                              float(beta.ppf(1 - alpha, shape_a, shape_b))],
        "interval_level": level, "shape_a": shape_a, "shape_b": shape_b,
        "reference_counts": {"alt": alt, "ref": ref}, "observed_ratio_is_latent_truth": False,
    }


def future_assay_count_interval(posterior, depth, *, level=0.9):
    """Beta-binomial prediction for a new independent assay, not latent coverage."""
    if posterior.get("status") != "available":
        return {"status": "unavailable", "reason": "no_allele_coverage", "interval": None}
    if isinstance(depth, bool) or not isinstance(depth, int) or depth < 1:
        raise ContractError("invalid_assay_depth")
    from scipy.stats import betabinom

    lower, upper = betabinom.interval(level, depth, posterior["shape_a"], posterior["shape_b"])
    return {
        "status": "available", "interval_target": "future_assay_observation", "depth": depth,
        "endpoint": "alt_count", "interval": [int(lower), int(upper)], "interval_level": level,
    }


def frozen_experiment(protocol, sources, split_receipt, eligibility):
    """Create a hash-linked experiment receipt, including an honest empty cohort."""
    frozen_protocol = freeze_protocol(protocol)
    eligible = [row for row in eligibility if row.get("eligible_tasks")]
    result = {
        "protocol": frozen_protocol, "sources": sources, "splits": split_receipt,
        "eligibility": eligibility, "eligible_observations": len(eligible),
        "eligible_patients": len({row.get("patient_id") for row in eligible if row.get("patient_id")}),
        "status": "ready" if eligible else "blocked",
        "reasons": [] if eligible else ["insufficient_paired_patients"],
        "biological_validation": "not_run", "clinical_release": False,
    }
    return freeze_manifest(result)
