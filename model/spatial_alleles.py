"""Allele-resolved spatial measurements, count posteriors and MRI projection.

The primary endpoint is RNA alternate/eligible molecules for a declared variant.
It is distinct from DNA VAF, gene abundance, protein amount and regulatory effect.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.stats import beta, betabinom

from onkorag.data.spatial_mri.contract import ContractError, sha256_json
from onkorag.imaging.spatial_mri_registration import validate_molecular_weights

SCHEMA_VERSION = "talos.spatial-mri.allele-measurement.v1"


def _count(value, name="count"):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ContractError("invalid_allele_counts", name)
    return value


def _level(level):
    if isinstance(level, bool) or not isinstance(level, (float, int)) or not 0 < level < 1:
        raise ContractError("invalid_interval_level")
    return float(level)


def _molecule_key(read):
    if not isinstance(read, dict):
        raise ContractError("invalid_molecule_read")
    if read.get("molecule_id"):
        return ("molecule", str(read["molecule_id"]))
    if not read.get("barcode") or not read.get("umi") or not read.get("gene"):
        raise ContractError("missing_molecule_identity")
    return ("barcoded", str(read["barcode"]), str(read["gene"]), str(read["umi"]),
            str(read.get("fragment_id", "")))


def deduplicate_molecules(reads):
    """Collapse PCR/read/mate duplicates, quarantining conflicting allele calls."""
    if not isinstance(reads, list):
        raise ContractError("invalid_molecule_reads")
    groups = {}
    for read in reads:
        groups.setdefault(_molecule_key(read), set()).add(str(read.get("allele", "uncallable")).lower())
    counts = {"alt": 0, "ref": 0, "other": 0, "uncallable": 0}
    members = {key: [] for key in counts}
    for key, calls in sorted(groups.items(), key=repr):
        allele = next(iter(calls)) if len(calls) == 1 and next(iter(calls)) in counts else "uncallable"
        counts[allele] += 1
        members[allele].append(repr(key))
    return {
        **counts, "eligible": counts["alt"] + counts["ref"],
        "unique_molecules": len(groups), "duplicates_removed": len(reads) - len(groups),
        "molecule_ids": members, "deduplication_unit": "molecule_id_or_barcode_gene_umi_fragment",
        "overlapping_mates": "one_fragment_call_conflicts_uncallable",
    }


def fraction_posterior(alt, ref, *, other=0, prior_concentration=1.0, level=0.9,
                       evidence_class="measured"):
    """Conjugate binomial baseline with explicit nonzero uncertainty at ALT=0."""
    alt, ref, other = _count(alt, "alt"), _count(ref, "ref"), _count(other, "other")
    level = _level(level)
    if (isinstance(prior_concentration, bool) or not isinstance(prior_concentration, (int, float))
            or not math.isfinite(prior_concentration) or prior_concentration <= 0):
        raise ContractError("invalid_prior_concentration")
    if evidence_class not in {"measured", "synthetic"}:
        raise ContractError("invalid_evidence_class")
    if alt + ref == 0:
        return {
            "schema_version": SCHEMA_VERSION, "status": "unavailable", "reason": "no_allele_coverage",
            "estimate": None, "credible_interval": None, "evidence_class": "absent",
            "alt": alt, "ref": ref, "other": other, "eligible_molecules": 0,
            "measurement_status": "unavailable", "prediction_status": "not_run",
            "clinical_release": False,
        }
    a, b = alt + prior_concentration / 2, ref + prior_concentration / 2
    alpha = (1 - level) / 2
    return {
        "schema_version": SCHEMA_VERSION, "status": "available", "reason": None,
        "endpoint": "rna_alt_fraction", "units": "alt_eligible_molecules_per_eligible_molecule",
        "estimate": float(a / (a + b)), "posterior_mean": float(a / (a + b)),
        "credible_interval": [float(beta.ppf(alpha, a, b)), float(beta.ppf(1 - alpha, a, b))],
        "interval_target": "latent_allele_fraction", "interval_level": level,
        "shape_a": float(a), "shape_b": float(b), "prior_concentration": prior_concentration,
        "alt": alt, "ref": ref, "other": other, "eligible_molecules": alt + ref,
        "observation_model": "binomial_given_eligible_molecules", "evidence_class": evidence_class,
        "measurement_status": evidence_class, "prediction_status": "not_applicable",
        "observed_ratio_is_latent_truth": False, "clinical_release": False,
    }


def predictive_alt_interval(posterior, depth, *, overdispersion=0.0, level=0.9):
    """Future ALT-count interval, allowing independently calibrated overdispersion."""
    if posterior.get("status") != "available":
        return {"status": "unavailable", "reason": "no_allele_coverage", "interval": None}
    _count(depth, "depth")
    if depth == 0:
        return {"status": "unavailable", "reason": "no_allele_coverage", "interval": None}
    if not isinstance(overdispersion, (int, float)) or isinstance(overdispersion, bool) or not 0 <= overdispersion < 1:
        raise ContractError("invalid_overdispersion")
    level = _level(level)
    # Add calibrated intraclass correlation to the existing count posterior;
    # multiplying its shapes by (1-rho)/rho could instead reduce variance.
    total_concentration = posterior["shape_a"] + posterior["shape_b"]
    factor = 1 / (1 + overdispersion * total_concentration)
    a, b = posterior["shape_a"] * factor, posterior["shape_b"] * factor
    lower, upper = betabinom.interval(level, depth, a, b)
    return {
        "status": "available", "interval_target": "future_assay_observation",
        "endpoint": "alt_count", "depth": depth, "overdispersion": overdispersion,
        "interval": [int(lower), int(upper)], "interval_level": level,
        "not_latent_fraction_coverage": True,
    }


def mapping_bias_control(alt, ref, *, alt_mappability, ref_mappability,
                         wasp_filter_passed, independent_control, tolerance=0.05):
    """Use independently calibrated allele mappability; biased raw counts fail QC."""
    alt, ref = _count(alt), _count(ref)
    values = (alt_mappability, ref_mappability)
    if any(isinstance(value, bool) or not isinstance(value, (int, float))
           or not math.isfinite(value) or value <= 0 for value in values):
        raise ContractError("invalid_mappability_control")
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not 0 < tolerance < 0.5:
        raise ContractError("invalid_mapping_tolerance")
    if alt + ref == 0:
        return {"status": "unavailable", "reason": "no_allele_coverage", "estimate": None}
    naive = alt / (alt + ref)
    corrected_alt, corrected_ref = alt / alt_mappability, ref / ref_mappability
    corrected = corrected_alt / (corrected_alt + corrected_ref)
    calibrated = abs(corrected - 0.5) <= tolerance
    passed = wasp_filter_passed is True and independent_control is True and calibrated
    return {
        "status": "available" if passed else "unavailable", "qc_pass": passed,
        "reason": None if passed else "failed_mapping_bias_qc",
        "naive_fraction": naive, "bias_corrected_fixture_fraction": corrected,
        "independent_control": independent_control is True, "wasp_filter_passed": wasp_filter_passed is True,
        "real_biological_calibration": False, "clinical_release": False,
    }


def transcript_compatibility(record):
    """Return isoform/haplotype support without inventing a combined mutant sequence."""
    if not isinstance(record, dict):
        raise ContractError("invalid_transcript_record")
    variant_ids = record.get("variant_ids") or [record.get("variant_id")]
    if not all(variant_ids):
        raise ContractError("variant_ascertainment_required")
    candidates = record.get("candidate_haplotypes")
    if len(variant_ids) > 1 and record.get("phasing_status") == "unphased":
        return {
            "status": "unavailable", "reason": "unphased", "estimate": None,
            "candidate_haplotypes": candidates or ["unresolved_haplotypes"],
            "mutant_protein_sequence": None, "clinical_release": False,
        }
    if record.get("isoform_status") == "ambiguous":
        return {"status": "unavailable", "reason": "ambiguous_isoform", "estimate": None}
    if record.get("coding") is False:
        return {"status": "unavailable", "reason": "noncoding_variant_target_gene_required",
                "estimate": None, "endpoint": "target_gene_expression_not_variant_transcript"}
    if record.get("transcript_match") is not True:
        return {"status": "unavailable", "reason": "outside_captured_transcript", "estimate": None}
    if record.get("absolute_abundance_requested") is True:
        missing = [field for field in ("capture_efficiency", "volume_mm3", "transcript_denominator")
                   if record.get(field) is None]
        if missing:
            return {"status": "unavailable", "reason": "missing_capture_or_volume", "missing_fields": missing,
                    "absolute_abundance": None}
    return {"status": "available", "reason": None, "variant_ids": variant_ids,
            "sequence_provenance": "phased_transcript_context", "clinical_release": False}


def rna_dna_context(rna_posterior, *, dna_vaf=None, copy_number=None, purity=None):
    """Retain genomic context without equating RNA imbalance with dosage or VAF."""
    if rna_posterior.get("status") != "available":
        return {"status": "unavailable", "reason": "no_allele_coverage", "regulatory_effect": "not_inferred"}
    return {
        "rna_alt_fraction": rna_posterior["estimate"], "dna_vaf": dna_vaf,
        "copy_number_context": copy_number if copy_number is not None else "unknown",
        "purity": purity, "rna_equals_dna": False, "dosage_alone_is_regulatory_effect": False,
        "regulatory_effect": "not_inferred", "clone_fraction": "requires_separate_validated_dna_mixture_model",
    }


def aggregate_allele_counts(observations, weights=None):
    """Pool numerators and denominators, never spot-level fractions."""
    if not observations:
        raise ContractError("empty_allele_observations")
    counts = []
    for row in observations:
        alt, total = _count(row["alt"], "alt"), _count(row["total"], "total")
        if alt > total:
            raise ContractError("invalid_allele_counts", "alt exceeds eligible total")
        counts.append([alt, total])
    counts = np.asarray(counts, dtype=np.float64)
    if weights is None:
        weights = np.ones((len(observations), 1))
    weights = validate_molecular_weights(weights)
    numerator = weights.T @ counts[:, 0]
    denominator = weights.T @ counts[:, 1]
    fraction = np.full(weights.shape[1], np.nan)
    available = denominator > 0
    np.divide(numerator, denominator, out=fraction, where=available)
    return {
        "alt_contributions": numerator, "eligible_contributions": denominator,
        "fraction": [float(value) if ok else None for value, ok in zip(fraction, available)],
        "available": available.tolist(),
        "support": weights.sum(axis=0), "uncovered_support": 1 - np.minimum(weights.sum(axis=0), 1),
        "aggregation": "transported_numerator_divided_by_transported_denominator",
    }


def project_allele_posterior(observations, weights, *, draws=4000, seed=20261213, level=0.9):
    """Project compatible ALT and eligible support through one nonnegative operator."""
    if isinstance(draws, bool) or not isinstance(draws, int) or draws < 100:
        raise ContractError("invalid_posterior_draw_count")
    level = _level(level)
    if not observations:
        raise ContractError("empty_allele_observations")
    posteriors = [row if "shape_a" in row else fraction_posterior(row["alt"], row["ref"])
                  for row in observations]
    if any(row["status"] != "available" for row in posteriors):
        raise ContractError("no_allele_coverage")
    weights = validate_molecular_weights(weights)
    if len(posteriors) != weights.shape[0]:
        raise ContractError("allele_support_mismatch")
    totals = np.asarray([row["eligible_molecules"] for row in posteriors], dtype=np.float64)
    rng = np.random.default_rng(seed)
    fractions = np.stack([rng.beta(row["shape_a"], row["shape_b"], size=draws) for row in posteriors], axis=1)
    numerator = (fractions * totals[None, :]) @ weights
    denominator = totals[None, :] @ weights
    available = denominator[0] > 0
    mean = np.full(weights.shape[1], np.nan)
    lower = np.full(weights.shape[1], np.nan)
    upper = np.full(weights.shape[1], np.nan)
    for target in np.flatnonzero(available):
        values = numerator[:, target] / denominator[:, target]
        mean[target] = np.mean(values)
        lower[target], upper[target] = np.quantile(values, [(1 - level) / 2, 1 - (1 - level) / 2])
    support = weights.sum(axis=0)
    evidence_class = "synthetic" if all(row.get("evidence_class") == "synthetic" for row in posteriors) else "measured"
    return {
        "schema_version": SCHEMA_VERSION, "endpoint": "rna_alt_fraction",
        "units": "alt_eligible_molecules_per_eligible_molecule",
        "evidence_class": evidence_class,
        "estimate": [float(value) if ok else None for value, ok in zip(mean, available)],
        "credible_interval": [[float(lo), float(hi)] if ok else [None, None]
                              for lo, hi, ok in zip(lower, upper, available)],
        "available": available.tolist(),
        "measurement_status": [evidence_class if ok else "unavailable" for ok in available],
        "interval_target": "latent_allele_fraction", "interval_level": level,
        "uncovered_support": 1 - np.minimum(support, 1), "support_weights_sum": support,
        "draws": draws, "seed": seed, "operator": "nonnegative_geometric_reporting_support",
        "mri_psf_used_as_molecular_weights": False, "clinical_release": False,
    }


def spatial_pool(observations, weights, *, compartments=None, protect_boundaries=True):
    """Report support expansion and prevent accidental cross-clone smoothing."""
    weights = validate_molecular_weights(weights)
    if compartments is not None and protect_boundaries:
        if len(compartments) != len(observations):
            raise ContractError("compartment_support_mismatch")
        for source, targets in enumerate(weights):
            for target in np.flatnonzero(targets > 0):
                for other in np.flatnonzero(weights[:, target] > 0):
                    if compartments[source] != compartments[other]:
                        raise ContractError("protected_boundary_crossed")
    pooled = aggregate_allele_counts(observations, weights)
    pooled["effective_support_sources"] = (weights > 0).sum(axis=0)
    pooled["single_spot_resolution_claim"] = False
    return pooled


def linked_locus_evidence(locus_reads, *, phased=False):
    """Track shared UMIs across loci; duplicated views add no independent molecules."""
    if not isinstance(locus_reads, dict) or not locus_reads:
        raise ContractError("empty_linked_locus_evidence")
    molecule_loci = {}
    per_locus = {}
    for locus, reads in sorted(locus_reads.items()):
        keys = {_molecule_key(read) for read in reads}
        per_locus[locus] = len(keys)
        for key in keys:
            molecule_loci.setdefault(key, set()).add(locus)
    unique = len(molecule_loci)
    return {
        "per_locus_molecules": per_locus, "independent_molecule_count": unique,
        "sum_is_not_independent_count": sum(per_locus.values()) != unique,
        "shared_molecules": sum(len(loci) > 1 for loci in molecule_loci.values()),
        "haplotype_status": "phased" if phased else "unphased",
        "candidate_haplotypes": None if phased or len(locus_reads) == 1 else "unresolved",
        "composite_independent_likelihood": False, "precision_gain_from_duplicate_views": False,
    }
