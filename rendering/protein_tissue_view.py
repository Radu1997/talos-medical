"""Offline structure evidence and assumed-scenario tissue visualizations.

Measured MRI pixels remain unchanged. All molecular rates and tissue states are
labeled assumptions; missing evidence is not rendered as zero or high confidence.
"""
from __future__ import annotations

import html
import io
import json
import os
from pathlib import Path

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError
from onkorag.model.protein_tissue_uncertainty import summarize_draws, weighted_mean
from onkorag.workflows.ispy1_synthetic_st import (
    ROOT, _affine_point, _display_crop_support_slice, _display_mask_slice,
)

SCHEMA = "talos.protein-tissue-view.v1"


def _pyplot():
    cache = ROOT / ".tmp/matplotlib"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as error:
        raise ContractError("plotting_dependencies_unavailable", "matplotlib is required") from error
    return plt


def _png(figure, plt):
    output = io.BytesIO()
    figure.savefig(output, format="png", dpi=140, bbox_inches="tight", facecolor=figure.get_facecolor(),
                   metadata={"Software": SCHEMA})
    plt.close(figure)
    return output.getvalue()


def project_supported_spots(geometry, voxel_ijk, *, slab_mm=4.0):
    """Project native-crop coordinates using the verified transposed-MRI convention."""
    if isinstance(slab_mm, bool) or not isinstance(slab_mm, (int, float)) or not np.isfinite(slab_mm) or slab_mm <= 0:
        raise ContractError("invalid_display_slab")
    voxel_ijk = np.asarray(voxel_ijk, dtype=np.float64)
    if voxel_ijk.ndim != 2 or voxel_ijk.shape[1] != 3:
        raise ContractError("invalid_spot_coordinates")
    world = _affine_point(geometry["crop_affine"], voxel_ijk)
    mri_ijk = _affine_point(np.linalg.inv(geometry["mri_affine"]), world)
    tumour_mri = _affine_point(geometry["mask_to_mri"], np.argwhere(geometry["mask"]))
    slice_index = int(np.clip(np.rint(np.median(tumour_mri[:, 2])), 0, geometry["mri"].shape[2] - 1))
    slab = np.abs(mri_ijk[:, 2] - slice_index) <= slab_mm / (2 * float(geometry["mri_zooms"][2]))
    if not np.any(slab):
        raise ContractError("no_spots_in_display_slab")
    slab_points = mri_ijk[slab]
    pixels = np.rint(slab_points[:, :2]).astype(np.int64)
    if np.any(pixels < 0) or np.any(pixels >= np.asarray(geometry["mri"].shape[:2])):
        raise ContractError("display_spot_outside_mri_fov")
    background = geometry["mri"][:, :, slice_index].T
    mask_slice = _display_mask_slice(geometry, slice_index)
    support_slice = _display_crop_support_slice(geometry, slice_index)
    normalization = geometry["normalization"]
    threshold = (normalization["lower"] + geometry["support_contract"]["normalized_intensity_threshold"]
                 * (normalization["upper"] - normalization["lower"]))
    intensity = background[pixels[:, 0], pixels[:, 1]]
    keep = (support_slice[pixels[:, 0], pixels[:, 1]]
            & ((intensity > threshold) | mask_slice[pixels[:, 0], pixels[:, 1]]))
    selected = np.flatnonzero(slab)[keep]
    if not len(selected):
        raise ContractError("no_tissue_supported_spots_in_display_slab")
    return {
        "background": background, "mask_slice": mask_slice, "slice_index": slice_index,
        "points": mri_ijk[selected], "selected_spot_indices": selected,
        "slab_candidate_spots": int(slab.sum()), "displayed_spots": len(selected),
        "display_array_order": "mri_transposed_to_j_i_scatter_x_i_y_j",
        "display_threshold": float(threshold),
    }


def _map_axis(axis, projection, values, *, title, cmap, vmin, vmax, plt, colorbar_label):
    axis.set_facecolor("#10151c")
    axis.imshow(projection["background"], cmap="gray", origin="upper", vmin=0,
                vmax=max(float(np.percentile(projection["background"][projection["background"] > 0], 99.5)), 1e-8))
    if projection["mask_slice"].any() and not projection["mask_slice"].all():
        axis.contour(projection["mask_slice"].astype(float), levels=[0.5], colors=["#5eead4"], linewidths=0.8)
    scatter = axis.scatter(projection["points"][:, 0], projection["points"][:, 1], c=values,
                           cmap=cmap, vmin=vmin, vmax=vmax, s=32, alpha=0.88,
                           edgecolors="white", linewidths=0.2)
    axis.set_title(title, color="white", fontsize=11)
    axis.set_xticks([])
    axis.set_yticks([])
    colorbar = plt.colorbar(scatter, ax=axis, fraction=0.046, pad=0.025)
    colorbar.set_label(colorbar_label, color="white", fontsize=8)
    colorbar.ax.yaxis.set_tick_params(color="white", labelcolor="white", labelsize=8)
    colorbar.outline.set_edgecolor("white")


def render_tissue_ensemble(geometry, voxel_ijk, states, weights, *, scenario_name,
                           joint_draw_ids, selected_draw_id=None, level=0.90):
    """Show mean, pointwise interval width, and one actual joint realization."""
    values = np.asarray(states, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != len(voxel_ijk) or not np.isfinite(values).all():
        raise ContractError("invalid_tissue_ensemble")
    if len(joint_draw_ids) != len(values):
        raise ContractError("joint_draw_shape_mismatch")
    summary = summarize_draws(values, weights, level=level, interval_kind="scenario_range")
    draw_id = joint_draw_ids[0] if selected_draw_id is None else selected_draw_id
    if draw_id not in joint_draw_ids:
        raise ContractError("unknown_joint_draw", draw_id)
    realization = values[joint_draw_ids.index(draw_id)]
    projection = project_supported_spots(geometry, voxel_ijk)
    selected = projection["selected_spot_indices"]
    plt = _pyplot()
    figure, axes = plt.subplots(1, 3, figsize=(17, 6), facecolor="#10151c")
    width = summary["upper"] - summary["lower"]
    _map_axis(axes[0], projection, summary["estimate"][selected], title=f"{scenario_name}: scenario mean",
              cmap="viridis", vmin=0, vmax=1, plt=plt, colorbar_label="viable fraction (assumed)")
    _map_axis(axes[1], projection, width[selected], title=f"Pointwise {level:.0%} scenario-range width",
              cmap="magma", vmin=0, vmax=max(float(width[selected].max()), 1e-8), plt=plt,
              colorbar_label="upper − lower (not calibrated coverage)")
    _map_axis(axes[2], projection, realization[selected], title=f"Actual joint realization: {draw_id}",
              cmap="viridis", vmin=0, vmax=1, plt=plt, colorbar_label="viable fraction (assumed)")
    figure.suptitle("ASSUMED TISSUE SCENARIO — NOT A PATIENT PREDICTION OR MEASURED PROTEIN EFFECT",
                    color="#fde68a", fontsize=13, fontweight="bold", y=0.99)
    figure.text(0.5, 0.015,
                f"Unchanged measured MRI; coarse synthetic spots; slice {projection['slice_index']}. "
                "No cells are resolved. Pointwise scenario intervals are not whole-map coverage.",
                ha="center", color="#cbd5e1", fontsize=9)
    return _png(figure, plt), {
        "displayed_spots": len(selected), "slab_candidate_spots": projection["slab_candidate_spots"],
        "selected_joint_draw_id": draw_id, "interval_level": level,
        "interval_kind": "scenario_range", "pointwise_not_simultaneous": True,
        "display_array_order": projection["display_array_order"],
        "unsupported_regions_not_zero": True, "cells_resolved": False,
        "clinical_release": False,
    }


def render_paired_comparison(geometry, voxel_ijk, baseline, perturbed, weights):
    baseline, perturbed = np.asarray(baseline), np.asarray(perturbed)
    if baseline.shape != perturbed.shape or baseline.ndim != 2 or baseline.shape[1] != len(voxel_ijk):
        raise ContractError("paired_draw_shape_mismatch")
    baseline_mean = weighted_mean(baseline, weights)
    perturbed_mean = weighted_mean(perturbed, weights)
    delta = perturbed_mean - baseline_mean
    projection = project_supported_spots(geometry, voxel_ijk)
    selected = projection["selected_spot_indices"]
    plt = _pyplot()
    figure, axes = plt.subplots(1, 3, figsize=(17, 6), facecolor="#10151c")
    _map_axis(axes[0], projection, baseline_mean[selected], title="Baseline scenario mean",
              cmap="viridis", vmin=0, vmax=1, plt=plt, colorbar_label="viable fraction")
    _map_axis(axes[1], projection, perturbed_mean[selected], title="Perturbed scenario mean",
              cmap="viridis", vmin=0, vmax=1, plt=plt, colorbar_label="viable fraction")
    maximum = max(float(np.max(np.abs(delta[selected]))), 1e-8)
    _map_axis(axes[2], projection, delta[selected], title="Paired scenario difference",
              cmap="coolwarm", vmin=-maximum, vmax=maximum, plt=plt,
              colorbar_label="Δ viable fraction (assumed)")
    figure.suptitle("PAIRED ASSUMPTION SENSITIVITY — NOT AN INFERRED STRUCTURE EFFECT",
                    color="#fde68a", fontsize=13, fontweight="bold")
    figure.text(0.5, 0.015, "Same initial state, joint draws and random numbers. Shared seeds add no biological evidence.",
                ha="center", color="#cbd5e1", fontsize=9)
    return _png(figure, plt), {"displayed_spots": len(selected), "paired": True,
                               "display_array_order": projection["display_array_order"]}


def render_structure_evidence(geometries, audit):
    eligible = audit.get("reference_view_eligible_job_ids", [])
    if not eligible:
        raise ContractError("no_qualified_local_structure")
    plt = _pyplot()
    figure = plt.figure(figsize=(6 * len(eligible), 6), facecolor="#10151c")
    scatter = None
    for index, job_id in enumerate(eligible, start=1):
        geometry = geometries[job_id]
        coords = geometry["ca_coordinates"]
        axis = figure.add_subplot(1, len(eligible), index, projection="3d")
        scatter = axis.scatter(coords[:, 0], coords[:, 1], coords[:, 2], c=geometry["plddt"],
                               cmap="viridis", vmin=0, vmax=100, s=2, alpha=0.8)
        axis.set_title(f"{job_id[:12]}… | {len(coords)} CA residues", color="white", fontsize=10)
        axis.set_xticks([])
        axis.set_yticks([])
        axis.set_zticks([])
        axis.set_facecolor("#10151c")
    if scatter is not None:
        colorbar = figure.colorbar(scatter, ax=figure.axes, fraction=0.02, pad=0.02)
        colorbar.set_label("CIF CA B-factor / pLDDT confidence only", color="white")
        colorbar.ax.yaxis.set_tick_params(color="white", labelcolor="white")
    figure.suptitle("CACHED PREDICTED STRUCTURES — REFERENCE EVIDENCE ONLY",
                    color="#fde68a", fontsize=13, fontweight="bold")
    figure.text(0.5, 0.015,
                "Null mutation label ≠ wild type. Distinct model runs ≠ physical ensemble. Confidence ≠ activity or tissue effect.",
                ha="center", color="#cbd5e1", fontsize=9)
    return _png(figure, plt), {"structures_displayed": len(eligible), "structure_job_ids": eligible,
                               "functional_effect_inferred": False}


def render_mri_region(geometry, links):
    if not links.get("links"):
        raise ContractError("no_synthetic_region_for_display")
    voxel_ijk = np.asarray([row["voxel_ijk"] for row in links["links"]])
    counts = np.asarray([row["synthetic_gene_count"] for row in links["links"]])
    projection = project_supported_spots(geometry, voxel_ijk)
    selected = projection["selected_spot_indices"]
    plt = _pyplot()
    figure, axis = plt.subplots(figsize=(7.5, 6.5), facecolor="#10151c")
    _map_axis(axis, projection, np.log1p(counts[selected]),
              title="SYNTHETIC ERBB2-linked RNA region — NOT PATIENT PROTEIN",
              cmap="plasma", vmin=0, vmax=max(float(np.log1p(counts[selected]).max()), 1e-8),
              plt=plt, colorbar_label="log1p synthetic ERBB2 count")
    figure.text(0.5, 0.015, "Reference-transfer link only; patient genotype unverified; protein abundance and function unknown.",
                ha="center", color="#cbd5e1", fontsize=9)
    return _png(figure, plt), {"candidate_region_spots": len(links["links"]),
                               "displayed_region_spots": len(selected),
                               "display_array_order": projection["display_array_order"],
                               "measured_patient_protein": False}


def build_report(audit, links, *, scenario=None, summary=None, uncertainty=None, sensitivity=None):
    """Build a self-contained offline HTML report with local structure references."""
    rows = []
    for row in audit["entries"]:
        if row["gene"] != audit["target_gene"]:
            continue
        if row["status"] == "missing":
            rows.append(f"<tr><td>{html.escape(str(row['job_id']))}</td><td colspan='6'>Missing CIF</td></tr>")
            continue
        structure_link = f"structures/{row['job_id']}.cif"
        warnings = "; ".join(row.get("warnings", []))
        rows.append(
            f"<tr><td><a href='{structure_link}'>{html.escape(row['job_id'])}</a></td>"
            f"<td>{row['sequence_length']}</td><td><code>{row['sequence_sha256'][:16]}…</code></td>"
            f"<td><code>{row['coordinate_sha256'][:16]}…</code></td><td>{html.escape(row['status'])}</td>"
            f"<td>{html.escape(row['wild_type_status'])}</td><td>{html.escape(warnings)}</td></tr>"
        )
    sections = [f"""<!doctype html><html lang='en'><head><meta charset='utf-8'>
<title>Structure-linked tissue scenario explorer</title><style>
body{{font-family:system-ui,sans-serif;background:#10151c;color:#e2e8f0;max-width:1500px;margin:2rem auto;padding:0 1rem;line-height:1.5}}
h1,h2{{color:#fde68a}} .warning{{border-left:4px solid #f59e0b;padding:1rem;background:#292414}}
table{{border-collapse:collapse;width:100%;font-size:.88rem}}td,th{{border:1px solid #475569;padding:.45rem;text-align:left;vertical-align:top}}
a{{color:#67e8f9}} img{{max-width:100%;height:auto;background:#10151c;margin:.5rem 0}} code{{overflow-wrap:anywhere}}
</style></head><body><h1>Structure-linked tissue scenario explorer</h1>
<div class='warning'><strong>Reference structures + synthetic RNA + authored tissue assumptions.</strong>
No measured patient transcriptome, protein, molecular activity, calibrated tissue prediction, or clinical release.</div>
<h2>M0 — Cached structure audit</h2><p>{audit['target_entries']} ERBB2 candidates; {audit['distinct_coordinate_count']} distinct coordinate sets.
The index contains {audit['index_entries']} entries in total. Selection uses index order, not biological ranking.</p>
<table><thead><tr><th>Job / CIF</th><th>Residues</th><th>Sequence hash</th><th>Coordinate hash</th><th>Status</th><th>WT</th><th>Warnings</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table><img src='structure-evidence.png' alt='Cached predicted structure confidence views'>
<h2>Reference-transfer region link</h2><p>{links['selected_spots']} synthetic RNA spots linked to all eligible reference structures.
Patient genotype verified: <strong>false</strong>. Protein presence: {html.escape(links['protein_presence'])}.</p>
<img src='mri-region.png' alt='Synthetic ERBB2 region on unchanged measured MRI'>
<div class='warning'><strong>Unknown arrows:</strong> {html.escape('; '.join(links['unknown_arrows']))}.
Functional calibration: {html.escape(links['calibration_status'])}.</div>"""]
    if summary is not None:
        sections.append(f"""<h2>M1 — Authored tissue scenario</h2>
<p>Scenario: <code>{html.escape(scenario['scenario_id'])}</code>. Endpoint: {html.escape(scenario['endpoint'])};
duration: {scenario['duration']} {html.escape(scenario['duration_unit'])}; joint draws: {summary['joint_draws']}.
Activity, abundance, cell-context and model-form inputs are assumptions, not fold-derived effects.</p>
<img src='tissue-baseline.png' alt='Baseline tissue scenario uncertainty'>
<img src='tissue-perturbed.png' alt='Perturbed tissue scenario uncertainty'>
<img src='tissue-comparison.png' alt='Paired baseline and perturbed scenarios'>
<h2>Uncertainty and sensitivity</h2><ul>
<li>90% pointwise <strong>scenario ranges</strong>, not calibrated or simultaneous whole-map coverage.</li>
<li>Joint draw IDs and normalized weights are preserved; model-form alternatives are sensitivity choices.</li>
<li>No observation-noise model, physical equilibrium ensemble, patient-specific prediction, or biological validation.</li>
<li>Numerical convergence maximum absolute change: {uncertainty['numerical_convergence']['maximum_absolute_change']:.6g}.</li>
</ul><details><summary>Machine-readable uncertainty ledger</summary><pre>{html.escape(json.dumps(uncertainty, indent=2))}</pre></details>
<details><summary>Sensitivity ledger</summary><pre>{html.escape(json.dumps(sensitivity, indent=2))}</pre></details>""")
    sections.append("""<h2>Artifacts</h2><ul><li><a href='structure-audit.json'>Structure audit</a></li>
<li><a href='region-protein-links.json'>Region–protein links</a></li><li><a href='manifest.json'>Sealed manifest</a></li>
<li><a href='scenario.json'>Scenario parameters</a></li><li><a href='tissue-summary.json'>Tissue summary</a></li>
<li><a href='uncertainty-ledger.json'>Uncertainty ledger</a></li><li><a href='sensitivity.json'>Sensitivity</a></li></ul>
<p>No GPU, training, folding, provider call, source-data modification, or clinical validation was performed.</p></body></html>""")
    return "".join(sections).encode("utf-8")
