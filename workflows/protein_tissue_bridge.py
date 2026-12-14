"""Offline structure evidence explorer and assumed protein-tissue scenario.

M0 audits actual local CIF files. M1 propagates authored joint draws through a
coarse fixed-domain occupancy model. No fold, training, provider call, biological
calibration, or patient-specific molecular/tissue prediction is performed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError, sha256_json
from onkorag.integrations.protein_function_evidence import (
    SCHEMA as EVIDENCE_SCHEMA, audit_index, functional_mode_gate, region_protein_links,
)
from onkorag.model.protein_tissue_bridge import (
    STATE_NAMES, integrate_tissue, molecular_rates,
)
from onkorag.model.protein_tissue_uncertainty import (
    monte_carlo_diagnostics, regional_draw_statistics, summarize_draws,
    validate_joint_draws, weighted_association, weighted_mean,
)
from onkorag.rendering.protein_tissue_view import (
    build_report, render_mri_region, render_paired_comparison,
    render_structure_evidence, render_tissue_ensemble,
)
from onkorag.workflows.ispy1_synthetic_st import (
    deterministic_npz, load_geometry, source_paths, verify_export as verify_st_export,
)
from onkorag.workflows.spatial_mri import (
    dependency_receipt, export_artifact, reimport_artifact, sha256_file,
)

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "talos.protein-tissue-bridge.v1"
FIXTURE_TIME = "2026-12-13T00:00:00Z"
CODE_FILES = (
    "integrations/protein_function_evidence.py", "model/protein_tissue_bridge.py",
    "model/protein_tissue_uncertainty.py", "rendering/protein_tissue_view.py",
    "workflows/protein_tissue_bridge.py",
)


def _json(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ContractError("invalid_bridge_document", str(path))
    return value


def _json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def _atomic_write_once(path, payload):
    path = Path(path)
    if path.exists():
        if path.read_bytes() != payload:
            raise ContractError("artifact_already_exists", path.name)
        return "resumed"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary.write_bytes(payload)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return "completed"


def _implementation_hashes(root):
    package = Path(root) / "src/onkorag"
    return {name: sha256_file(package / name) for name in CODE_FILES}


def _validate_scenario(scenario):
    if scenario.get("schema_version") != "talos.protein-tissue-scenario.v1":
        raise ContractError("invalid_tissue_scenario")
    if scenario.get("mode") != "assumed_scenario" or scenario.get("clinical_release") is not False:
        raise ContractError("invalid_tissue_scenario_mode")
    draws = scenario.get("draws")
    if isinstance(draws, bool) or not isinstance(draws, int) or not 4 <= draws <= 512 or draws % 2:
        raise ContractError("invalid_scenario_draw_count")
    expected_initial = {
        "viable": "0.15 + 0.55 * tumour_fraction * (1 - necrotic_fraction)",
        "necrotic": "0.02 + 0.30 * necrotic_fraction",
        "remaining": "1 - viable - necrotic",
    }
    if any(scenario["initial_state"].get(key) != value for key, value in expected_initial.items()):
        raise ContractError("unsupported_initial_state_model")
    forms = scenario.get("model_forms")
    if (not isinstance(forms, list) or len(forms) != 2
            or {row.get("id") for row in forms} != {"multiplicative_v1", "saturating_v1"}):
        raise ContractError("invalid_model_form_scenario")
    weights = np.asarray([row.get("weight") for row in forms], dtype=np.float64)
    if not np.isfinite(weights).all() or np.any(weights <= 0) or not math.isclose(weights.sum(), 1.0):
        raise ContractError("invalid_model_form_weights")
    for name in ("activity", "abundance", "cell_context"):
        row = scenario["molecular_draws"].get(name, {})
        lower, upper = row.get("lower"), row.get("upper")
        if (row.get("distribution") != "uniform"
                or any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                       for value in (lower, upper)) or not 0 < lower < upper):
            raise ContractError("invalid_molecular_scenario", name)
    output = np.asarray(scenario.get("output_times_days"), dtype=np.float64)
    horizon = scenario.get("duration")
    if (scenario.get("duration_unit") != "days" or scenario.get("dt_unit") != "days"
            or output.ndim != 1 or not len(output) or output[0] != 0 or np.any(np.diff(output) <= 0)
            or output[-1] != horizon):
        raise ContractError("invalid_tissue_time_grid")
    if scenario["perturbation"].get("paired_common_random_numbers") is not True:
        raise ContractError("paired_draws_required")
    return scenario


def _config_identity(root, scenario, st_manifest, structure_audit, implementation_hashes):
    return {
        "schema_version": SCHEMA,
        "scenario": scenario,
        "st_artifact_sha256": st_manifest["artifact_sha256"],
        "structure_audit_sha256": sha256_json(structure_audit),
        "implementation_hashes": implementation_hashes,
    }


def _initial_state(data):
    tumour = data["tumour_fraction"].astype(np.float64)
    necrotic = data["necrotic_fraction"].astype(np.float64)
    viable = 0.15 + 0.55 * tumour * (1 - necrotic)
    necrosis = 0.02 + 0.30 * necrotic
    remaining = 1 - viable - necrosis
    initial = np.stack((viable, necrosis, remaining), axis=1)
    if np.any(initial < 0) or not np.allclose(initial.sum(axis=1), 1.0, rtol=0, atol=1e-10):
        raise ContractError("invalid_synthetic_initial_state")
    return initial


def _draw_parameters(scenario):
    draws = scenario["draws"]
    rng = np.random.default_rng(scenario["seed"])
    parameters = {}
    for name in ("activity", "abundance", "cell_context"):
        definition = scenario["molecular_draws"][name]
        parameters[name] = rng.uniform(definition["lower"], definition["upper"], draws)
    forms, weights = [], []
    per_form = draws // len(scenario["model_forms"])
    for row in scenario["model_forms"]:
        forms.extend([row["id"]] * per_form)
        weights.extend([row["weight"] / per_form] * per_form)
    ids = [f"joint-{index:06d}" for index in range(draws)]
    validated = validate_joint_draws(ids, weights, {**parameters, "model_form_id": np.asarray(forms)})
    return validated


def _scenario_ensemble(scenario, data, initial, target_mask):
    draws = _draw_parameters(scenario)
    count, spots = scenario["draws"], len(initial)
    activity = np.repeat(draws["parameters"]["activity"][:, None], spots, axis=1)
    abundance = np.repeat(draws["parameters"]["abundance"][:, None], spots, axis=1)
    context = np.repeat(draws["parameters"]["cell_context"][:, None], spots, axis=1)
    perturbed_activity = activity.copy()
    perturbation = scenario["perturbation"]
    perturbed_activity[:, target_mask] *= perturbation["activity_multiplier"]
    perturbed_abundance = abundance * perturbation["abundance_multiplier"]
    perturbed_context = context * perturbation["context_multiplier"]
    baseline_rates = np.empty((count, spots, 3), dtype=np.float64)
    perturbed_rates = np.empty_like(baseline_rates)
    rate_parameters = scenario["rate_parameters"]
    common = {key: rate_parameters[key] for key in (
        "base_proliferation_per_day", "death_per_day", "clearance_per_day",
        "oxygen_proliferation_floor", "oxygen_death_multiplier", "saturation_scale",
    )}
    oxygen = data["oxygen"].astype(np.float64)
    for index, form in enumerate(draws["parameters"]["model_form_id"]):
        baseline_rates[index] = molecular_rates(
            activity=activity[index], abundance=abundance[index], cell_context=context[index],
            model_form=str(form), oxygen=oxygen, **common,
        )["rates_per_day"]
        perturbed_rates[index] = molecular_rates(
            activity=perturbed_activity[index], abundance=perturbed_abundance[index],
            cell_context=perturbed_context[index], model_form=str(form), oxygen=oxygen, **common,
        )["rates_per_day"]
    tiled_initial = np.tile(initial, (count, 1))
    integration = {
        "duration": scenario["duration"], "duration_unit": scenario["duration_unit"],
        "dt": scenario["dt"], "dt_unit": scenario["dt_unit"],
        "output_times": scenario["output_times_days"],
    }
    baseline = integrate_tissue(tiled_initial, baseline_rates.reshape(-1, 3), **integration)
    perturbed = integrate_tissue(tiled_initial, perturbed_rates.reshape(-1, 3), **integration)
    shape = (len(scenario["output_times_days"]), count, spots, 3)
    baseline, perturbed = baseline.reshape(shape), perturbed.reshape(shape)
    refined = integrate_tissue(
        tiled_initial, baseline_rates.reshape(-1, 3),
        duration=scenario["duration"], duration_unit=scenario["duration_unit"],
        dt=scenario["dt"] / scenario["numerical_convergence"]["refinement_factor"],
        dt_unit=scenario["dt_unit"], output_times=[scenario["duration"]],
    )[0].reshape(count, spots, 3)
    convergence_change = float(np.max(np.abs(refined - baseline[-1])))
    return {
        "draws": draws, "activity": activity, "abundance": abundance, "cell_context": context,
        "baseline_rates_per_day": baseline_rates, "perturbed_rates_per_day": perturbed_rates,
        "baseline": baseline, "perturbed": perturbed,
        "convergence_change": convergence_change,
        "convergence_passed": convergence_change <= scenario["numerical_convergence"]["maximum_absolute_tolerance"],
    }


def _regional_ensemble(states, region_ids, physical_weights):
    times = range(states.shape[0])
    per_time = []
    for time_index in times:
        by_region = regional_draw_statistics(states[time_index], region_ids, physical_weights)
        per_time.append(by_region)
    regions = sorted(per_time[0])
    return np.stack([np.stack([per_time[t][region] for region in regions], axis=1)
                     for t in times], axis=0), regions


def _summary(regional, regions, weights, scenario):
    result = {}
    for region_index, region in enumerate(regions):
        states = {}
        for state_index, state_name in enumerate(STATE_NAMES):
            values = regional[:, :, region_index, state_index]
            summaries = [summarize_draws(values[time_index], weights, level=scenario["interval_level"],
                                         interval_kind="scenario_range", interval_target=state_name)
                         for time_index in range(values.shape[0])]
            states[state_name] = {
                "estimate": np.stack([row["estimate"] for row in summaries]).tolist(),
                "lower": np.stack([row["lower"] for row in summaries]).tolist(),
                "upper": np.stack([row["upper"] for row in summaries]).tolist(),
            }
        result[region] = {"time_days": scenario["output_times_days"], "states": states}
    return result


def generate_bridge(*, root=ROOT, case_id="ISPY1_1002", st_output=None,
                    scenario_path=None, output_dir=None, mode="assumed_scenario"):
    root = Path(root)
    st_output = Path(st_output) if st_output else root / "experiments/ispy1-spatial-mri" / case_id
    scenario_path = Path(scenario_path) if scenario_path else root / "experiments/protein-tissue-bridge/scenario.json"
    scenario = _validate_scenario(_json(scenario_path)) if mode == "assumed_scenario" else None
    if mode not in {"evidence_explorer", "assumed_scenario"}:
        raise ContractError("unsupported_bridge_execution_mode", mode)
    st_verification = verify_st_export(st_output, root=root)
    st_manifest = reimport_artifact(st_output / "manifest.json")
    structure_audit, geometries = audit_index(root, gene="ERBB2")
    gate = functional_mode_gate("evidence_explorer", structure_audit=structure_audit)
    if not gate["enabled"]:
        raise ContractError("no_qualified_local_structure")
    links = region_protein_links(st_output, structure_audit, geometries)
    implementation = _implementation_hashes(root)
    identity = _config_identity(root, scenario, st_manifest, structure_audit, implementation)
    config_hash = sha256_json(identity)[:24]
    output_dir = Path(output_dir) if output_dir else root / "experiments/protein-tissue-bridge" / case_id / config_hash
    writes, payloads = {}, {}

    def add(name, payload):
        payloads[name] = payload
        writes[name] = _atomic_write_once(output_dir / name, payload)

    add("structure-audit.json", _json_bytes(structure_audit))
    add("region-protein-links.json", _json_bytes(links))
    for job_id in structure_audit["reference_view_eligible_job_ids"]:
        entry = next(row for row in structure_audit["entries"] if row.get("job_id") == job_id)
        source = root / entry["source"]["relative"]
        add(f"structures/{job_id}.cif", source.read_bytes())
    paths = source_paths(root, case_id)
    geometry = load_geometry(paths["mri"]["path"], paths["mask"]["path"],
                             margin=st_manifest["derived_geometry"]["margin_voxels"])
    image, structure_display = render_structure_evidence(geometries, structure_audit)
    add("structure-evidence.png", image)
    image, region_display = render_mri_region(geometry, links)
    add("mri-region.png", image)
    scenario_result, summary, uncertainty, sensitivity = None, None, None, None
    display = {"structure": structure_display, "region": region_display}
    if mode == "assumed_scenario":
        with np.load(st_output / "spatial-counts.npz", allow_pickle=False) as data:
            genes = list(data["genes"])
            target_mask = ((data["tumour_fraction"] >= 0.5)
                           & (data["counts"][:, genes.index("ERBB2")] > 0)
                           & data["tissue_support"].astype(bool))
            initial = _initial_state(data)
            scenario_result = _scenario_ensemble(scenario, data, initial, target_mask)
            voxel_ijk = data["voxel_ijk"].copy()
            world_ras = data["world_ras_mm"].copy()
            crop_affine = data["crop_affine_ras_mm"].copy()
            crop_origin = data["crop_origin_ijk"].copy()
            region_ids = np.where(data["tumour_fraction"] >= 0.5,
                                  "synthetic_tumour_region", "surrounding_tissue")
            tissue_support = data["tissue_support"].copy()
            oxygen = data["oxygen"].copy()
        if not scenario_result["convergence_passed"]:
            raise ContractError("solver_convergence_failed", str(scenario_result["convergence_change"]))
        draws = scenario_result["draws"]
        weights = draws["draw_weight"]
        ids = draws["joint_draw_ids"]
        physical_weights = np.full(len(initial), scenario["physical_support"]["spot_weight_mm3"], dtype=np.float64)
        baseline_regions, regions = _regional_ensemble(scenario_result["baseline"], region_ids, physical_weights)
        perturbed_regions, _ = _regional_ensemble(scenario_result["perturbed"], region_ids, physical_weights)
        paired_regions = perturbed_regions - baseline_regions
        summary = {
            "schema_version": SCHEMA, "mode": mode, "endpoint": scenario["endpoint"],
            "units": "dimensionless_fraction", "time_value": scenario["duration"],
            "time_unit": scenario["duration_unit"], "state_names": list(STATE_NAMES),
            "joint_draws": len(ids), "joint_draw_ids": ids, "normalized_draw_weights": weights.tolist(),
            "region_names": regions, "regional_statistic_definition": "per_joint_draw_spot_volume_weighted_mean_then_scenario_summary",
            "regional_statistics": {
                "baseline": _summary(baseline_regions, regions, weights, scenario),
                "perturbed": _summary(perturbed_regions, regions, weights, scenario),
                "paired_delta": _summary(paired_regions, regions, weights, scenario),
            },
            "coverage": {"supported_spots": len(initial), "target_spots": int(target_mask.sum()),
                         "abstain_from_patient_prediction": True,
                         "unavailable_reasons": ["functional_assay_unqualified", "cell_rate_mapping_assumed",
                                                 "matched_tissue_validation_unavailable"]},
            "source_observation_origins": {"mri": "measured", "mask": "expert_annotation",
                                           "spatial_rna": "synthetic", "structures": "predicted",
                                           "molecular_rates": "authored_assumption"},
            "biological_validation_status": "not_run", "clinical_release": False,
        }
        diagnostics = {}
        for region_index, region in enumerate(regions):
            row = monte_carlo_diagnostics(baseline_regions[-1, :, region_index, 0], weights)
            row["weighted_mean_standard_error"] = float(row["weighted_mean_standard_error"])
            diagnostics[region] = row
        uncertainty = {
            "schema_version": "talos.protein-tissue-uncertainty.v1",
            "joint_draw_ids": ids, "draw_weight": weights.tolist(),
            "model_form_ids": draws["parameters"]["model_form_id"].tolist(),
            "weight_semantics": "integration_weights_and_equal_model_form_sensitivity_not_biological_prevalence",
            "dependence": "joint_draws_preserved_no_independent_voxel_noise_or_independent_resampling",
            "interval": {"level": scenario["interval_level"], "kind": "scenario_range",
                         "target": scenario["endpoint"], "pointwise_not_simultaneous": True},
            "sources": [
                {"name": "activity", "status": "authored_uniform_scenario", "structure_inferred": False},
                {"name": "abundance", "status": "authored_uniform_scenario", "rna_calibrated": False},
                {"name": "cell_context", "status": "authored_uniform_scenario"},
                {"name": "model_form", "status": "equal_weight_sensitivity_alternatives"},
                {"name": "geometry", "status": "deterministic_synthetic_support_not_measured_registration_uncertainty"},
                {"name": "observation_noise", "status": "not_simulated"},
            ],
            "monte_carlo": diagnostics,
            "numerical_convergence": {
                "maximum_absolute_change": scenario_result["convergence_change"],
                "tolerance": scenario["numerical_convergence"]["maximum_absolute_tolerance"],
                "passed": scenario_result["convergence_passed"],
                "solver": "fixed_step_RK4_invariant_rejection_no_clipping",
                "transport_clock_reused_as_growth_clock": False,
                "spatial_or_biological_convergence_established": False,
            },
            "observation_noise": "not_simulated_no_conditional_variance_claim_for_example",
            "biological_interval_calibration": "not_established", "clinical_release": False,
        }
        associations = {}
        for region_index, region in enumerate(regions):
            outcome = baseline_regions[-1, :, region_index, 0]
            associations[region] = {
                name: float(weighted_association(draws["parameters"][name], outcome, weights))
                for name in ("activity", "abundance", "cell_context")
            }
        by_form = {}
        for form in sorted(set(draws["parameters"]["model_form_id"])):
            selected = draws["parameters"]["model_form_id"] == form
            by_form[str(form)] = {
                region: float(weighted_mean(baseline_regions[-1, selected, region_index, 0], weights[selected]))
                for region_index, region in enumerate(regions)
            }
        sensitivity = {
            "schema_version": SCHEMA, "method": "weighted_association_under_authored_joint_scenario",
            "baseline_final_viable_associations": associations,
            "model_form_final_viable_means": by_form,
            "causal_sobol_claim": False, "independent_resampling_performed": False,
            "activity_abundance_nonidentifiability": "matching_product_can_give_same_rate_and_tissue_output",
            "paired_common_random_numbers_add_biological_evidence": False,
            "clinical_release": False,
        }
        arrays = {
            "schema": np.array(SCHEMA), "case_id": np.array(case_id),
            "state_names": np.array(STATE_NAMES), "joint_draw_ids": np.array(ids),
            "draw_weight": weights, "model_form_ids": draws["parameters"]["model_form_id"],
            "activity": scenario_result["activity"], "abundance": scenario_result["abundance"],
            "cell_context": scenario_result["cell_context"],
            "time_days": np.asarray(scenario["output_times_days"], dtype=np.float64),
            "initial_state": initial, "baseline_states": scenario_result["baseline"],
            "perturbed_states": scenario_result["perturbed"],
            "baseline_region_states": baseline_regions, "perturbed_region_states": perturbed_regions,
            "region_names": np.array(regions), "region_ids": region_ids,
            "physical_weights_mm3": physical_weights, "target_region_mask": target_mask,
            "supported_mask": tissue_support, "oxygen": oxygen, "voxel_ijk": voxel_ijk,
            "crop_origin_ijk": crop_origin, "crop_affine_ras_mm": crop_affine,
            "world_ras_mm": world_ras,
            "synthetic": np.array(True), "observed": np.array(False), "clinical_release": np.array(False),
        }
        add("tissue-ensemble.npz", deterministic_npz(arrays))
        add("scenario.json", scenario_path.read_bytes())
        add("tissue-summary.json", _json_bytes(summary))
        add("uncertainty-ledger.json", _json_bytes(uncertainty))
        add("sensitivity.json", _json_bytes(sensitivity))
        for name, states, title in (
            ("tissue-baseline.png", scenario_result["baseline"][-1, :, :, 0], "Baseline"),
            ("tissue-perturbed.png", scenario_result["perturbed"][-1, :, :, 0], "Perturbed"),
        ):
            image, metadata = render_tissue_ensemble(
                geometry, voxel_ijk, states, weights, scenario_name=title,
                joint_draw_ids=ids, level=scenario["interval_level"],
            )
            add(name, image)
            display[name] = metadata
        image, metadata = render_paired_comparison(
            geometry, voxel_ijk, scenario_result["baseline"][-1, :, :, 0],
            scenario_result["perturbed"][-1, :, :, 0], weights,
        )
        add("tissue-comparison.png", image)
        display["comparison"] = metadata
    report = build_report(structure_audit, links, scenario=scenario, summary=summary,
                          uncertainty=uncertainty, sensitivity=sensitivity)
    add("report.html", report)
    structure_hashes = {row["job_id"]: row["source"]["sha256"] for row in structure_audit["entries"]
                        if row.get("job_id") in structure_audit["reference_view_eligible_job_ids"]}
    manifest = {
        "schema_version": SCHEMA, "artifact_id": f"protein-tissue-{case_id.lower()}-{config_hash}",
        "created_at": FIXTURE_TIME, "mode": mode, "status": "reference_evidence_and_assumed_scenario",
        "config_hash": config_hash, "config_identity": identity,
        "implementation_hashes": implementation,
        "case_id": case_id, "endpoint": "tissue_viable_fraction" if scenario else None,
        "units": "dimensionless_fraction" if scenario else None,
        "time_value": scenario["duration"] if scenario else None,
        "time_unit": scenario["duration_unit"] if scenario else None,
        "source_mri": st_manifest["source_mri"], "source_mask": st_manifest["source_mask"],
        "source_st": {"relative": st_output.relative_to(root).as_posix(),
                      "artifact_sha256": st_manifest["artifact_sha256"],
                      "file_sha256": sha256_file(st_output / "manifest.json")},
        "source_structure_index": structure_audit["source_index"],
        "source_scenario": {"relative": scenario_path.relative_to(root).as_posix(),
                            "sha256": sha256_file(scenario_path)} if scenario else None,
        "protein_sequence_context_structure": {
            "gene": "ERBB2", "patient_genotype_verified": False,
            "structure_hashes": structure_hashes,
            "sequence_hashes": {row["job_id"]: row["sequence_sha256"] for row in structure_audit["entries"]
                                if row.get("job_id") in structure_hashes},
            "exact_context_qualified": False, "functional_assay_receipt": "unavailable",
            "model_receipt": "not_fitted", "domain_receipt": "assumed_scenario_only",
        },
        "linkage_origin": links["linkage_origin"],
        "parameter_source_ledger": scenario["rate_parameters"] if scenario else None,
        "state_names": list(STATE_NAMES) if scenario else [],
        "joint_draw_ids": summary["joint_draw_ids"] if summary else [],
        "normalized_draw_weights": summary["normalized_draw_weights"] if summary else [],
        "model_form_ids": uncertainty["model_form_ids"] if uncertainty else [],
        "estimate": "tissue-summary.json#/regional_statistics" if summary else None,
        "interval_bounds": {"artifact": "tissue-summary.json", **uncertainty["interval"]} if uncertainty else None,
        "regional_statistic_definition": summary["regional_statistic_definition"] if summary else None,
        "supported_mask": "tissue-ensemble.npz#/supported_mask" if scenario else "region-protein-links.json#/links",
        "unavailable_reasons": summary["coverage"]["unavailable_reasons"] if summary else ["functional_assay_unqualified"],
        "ood_flags": ["molecular_function_unmeasured", "cell_rate_mapping_assumed",
                      "coarse_spatial_support", "matched_tissue_validation_unavailable"],
        "effective_resolution": scenario["physical_support"]["effective_resolution"] if scenario else "synthetic_spots_only",
        "numerical_error_mc_diagnostics": "uncertainty-ledger.json" if uncertainty else "not_applicable",
        "source_observation_origins": summary["source_observation_origins"] if summary else {
            "mri": "measured", "spatial_rna": "synthetic", "structures": "predicted"},
        "structure_audit_summary": {key: structure_audit[key] for key in (
            "index_entries", "target_entries", "missing_entries", "reference_view_eligible_job_ids",
            "distinct_coordinate_count", "exact_duplicate_coordinate_groups")},
        "display": display, "source_files_modified": False,
        "synthetic": True, "observed_transcriptomes": 0, "measured_patient_protein": False,
        "eligible_for_training": False, "biological_validation_status": "not_run",
        "clinical_release": False,
        "resource_use": {"paid_api_calls": 0, "remote_gpu_jobs": 0, "training_jobs": 0,
                         "folding_jobs": 0, "large_downloads": 0},
        **dependency_receipt({
            "mri": st_manifest["source_mri"]["sha256"], "mask": st_manifest["source_mask"]["sha256"],
            "st_artifact": st_manifest["artifact_sha256"], "structure_index": structure_audit["source_index"]["sha256"],
            "scenario": sha256_file(scenario_path) if scenario else "0" * 64,
            **{f"code_{index}": value for index, value in enumerate(implementation.values())},
        }),
        "artifacts": {name: {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}
                      for name, payload in payloads.items()},
    }
    result = export_artifact(output_dir / "manifest.json", manifest)
    writes["manifest.json"] = result["status"]
    verification = verify_export(output_dir, root=root)
    return {
        "status": "verified_assumed_scenario" if scenario else "verified_evidence_explorer",
        "mode": mode, "config_hash": config_hash, "output_dir": str(output_dir.resolve()),
        "artifact_sha256": result["artifact"]["artifact_sha256"], "writes": writes,
        "structure_candidates": structure_audit["target_entries"],
        "structure_assets": len(structure_hashes), "linked_synthetic_spots": links["selected_spots"],
        "joint_draws": len(summary["joint_draw_ids"]) if summary else 0,
        "convergence": uncertainty["numerical_convergence"] if uncertainty else None,
        "verification": verification, "clinical_release": False,
    }


def verify_export(output_dir, *, root=ROOT):
    """Reimport artifacts and reject stale code, context, source, or scenario bytes."""
    root, output_dir = Path(root), Path(output_dir)
    manifest = reimport_artifact(output_dir / "manifest.json")
    if manifest.get("schema_version") != SCHEMA or manifest.get("clinical_release") is not False:
        raise ContractError("invalid_protein_tissue_manifest")
    for name, declared in manifest["artifacts"].items():
        path = output_dir / name
        if not path.is_file() or sha256_file(path) != declared["sha256"]:
            raise ContractError("artifact_hash_mismatch", name)
    st_output = root / manifest["source_st"]["relative"]
    verify_st_export(st_output, root=root)
    st_manifest = reimport_artifact(st_output / "manifest.json")
    if st_manifest["artifact_sha256"] != manifest["source_st"]["artifact_sha256"]:
        raise ContractError("stale_st_dependency")
    scenario = _json(root / manifest["source_scenario"]["relative"]) if manifest["source_scenario"] else None
    if scenario is not None:
        _validate_scenario(scenario)
        if sha256_file(root / manifest["source_scenario"]["relative"]) != manifest["source_scenario"]["sha256"]:
            raise ContractError("stale_scenario_dependency")
    structure_audit, _ = audit_index(root, gene="ERBB2")
    implementation = _implementation_hashes(root)
    identity = _config_identity(root, scenario, st_manifest, structure_audit, implementation)
    if sha256_json(identity)[:24] != manifest["config_hash"]:
        raise ContractError("stale_dependency_or_context")
    result = {"status": "verified", "artifact_hashes_verified": True,
              "source_hashes_verified": True, "dependency_context_current": True,
              "biological_validation": "not_run", "clinical_release": False}
    if manifest["mode"] == "assumed_scenario":
        with np.load(output_dir / "tissue-ensemble.npz", allow_pickle=False) as data:
            weights = data["draw_weight"]
            states = data["baseline_states"]
            perturbed = data["perturbed_states"]
            if (not math.isclose(float(weights.sum()), 1.0) or np.any(weights < 0)
                    or states.shape != perturbed.shape or states.ndim != 4 or states.shape[-1] != 3
                    or np.any(states < 0) or np.any(perturbed < 0)
                    or not np.all(data["supported_mask"].astype(bool))):
                raise ContractError("invalid_tissue_ensemble")
            simplex_error = max(float(np.max(np.abs(states.sum(axis=-1) - 1))),
                                float(np.max(np.abs(perturbed.sum(axis=-1) - 1))))
            if simplex_error > 1e-8:
                raise ContractError("tissue_simplex_mismatch")
            if list(data["joint_draw_ids"]) != manifest["joint_draw_ids"]:
                raise ContractError("joint_draw_mismatch")
            result.update({"joint_draws": len(weights), "supported_spots": states.shape[2],
                           "time_points": states.shape[0], "simplex_error": simplex_error})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--case", default="ISPY1_1002")
    parser.add_argument("--st-output", type=Path)
    parser.add_argument("--scenario", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--mode", choices=["evidence_explorer", "assumed_scenario"], default="assumed_scenario")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    if args.verify:
        if args.output is None:
            parser.error("--verify requires --output")
        result = verify_export(args.output, root=args.workspace)
    else:
        result = generate_bridge(root=args.workspace, case_id=args.case, st_output=args.st_output,
                                 scenario_path=args.scenario, output_dir=args.output, mode=args.mode)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
