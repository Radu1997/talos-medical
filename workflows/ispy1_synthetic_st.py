"""MRI-aligned synthetic spatial transcriptomics for deidentified I-SPY1 geometry.

The acquired NIfTI image and expert mask are read-only inputs. RNA counts, tissue
programs, spots and overlays are conspicuously synthetic; they are not observed
patient transcriptomes, biological validation or clinical output.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import zipfile

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError
from onkorag.imaging.spatial_mechanistic import (
    GENE_PANEL, TransportParameters, biochemical_log2_changes, derive_tissue_fields,
    model_contract, sample_spatial_counts, solve_transport,
)
from onkorag.workflows.spatial_mri import (
    dependency_receipt, export_artifact, reimport_artifact, sha256_file,
)

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "data/ispy1-tumor-seg/source.json"
REFERENCE = ROOT / "experiments/spatial-reference/priors.json"
OUT = ROOT / "experiments/ispy1-spatial-mri"
SCHEMA = "talos.ispy1-synthetic-spatial.v1"
REVIEWED_COMMIT = "e63d6dc5d1ad53052f1740acfd4dd0e1caf8169f"
FIXTURE_TIME = "2026-12-13T00:00:00Z"
LPS_FROM_RAS = np.diag([-1.0, -1.0, 1.0])


def _json(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ContractError("invalid_evidence_document", str(path))
    return value


def _case(case_id):
    if not isinstance(case_id, str) or not case_id.startswith("ISPY1_") or not case_id[6:].isdigit():
        raise ContractError("invalid_ispy1_case")
    return case_id


def source_paths(root, case_id):
    """Resolve only declared source files and verify their actual local bytes."""
    root = Path(root)
    case_id = _case(case_id)
    descriptor_path = root / "data/ispy1-tumor-seg/source.json"
    descriptor = _json(descriptor_path)
    mri_relative = (
        f"NIfTI-Files/images_bias-corrected_nifti/{case_id}/{case_id}_DCE_0001_N3.nii.gz"
    )
    mask_relative = f"NIfTI-Files/masks_stv_manual/{case_id}.nii.gz"
    result = {}
    for name, relative in (("mri", mri_relative), ("mask", mask_relative)):
        declared = descriptor.get("files", {}).get(relative)
        if not isinstance(declared, dict):
            raise ContractError("undeclared_ispy1_source", relative)
        path = root / "data/ispy1-tumor-seg" / relative
        if not path.is_file():
            raise ContractError("required_evidence_missing", relative)
        actual = sha256_file(path)
        if actual != declared.get("sha256"):
            raise ContractError("source_hash_mismatch", relative)
        result[name] = {
            "path": path, "relative": (Path("data/ispy1-tumor-seg") / relative).as_posix(),
            "sha256": actual, "bytes": path.stat().st_size,
        }
    result["descriptor"] = {
        "relative": "data/ispy1-tumor-seg/source.json",
        "sha256": sha256_file(descriptor_path), "revision": descriptor.get("revision"),
        "source_url": descriptor.get("original_source"), "license": descriptor.get("license"),
    }
    return result


def _affine_point(affine, ijk):
    ijk = np.asarray(ijk, dtype=np.float64)
    if ijk.ndim != 2 or ijk.shape[1] != 3 or not np.isfinite(ijk).all():
        raise ContractError("invalid_physical_points")
    return ijk @ np.asarray(affine, dtype=np.float64)[:3, :3].T + np.asarray(affine)[:3, 3]


def _normalise_intensity(values):
    values = np.asarray(values, dtype=np.float64)
    positive = values[np.isfinite(values) & (values > 0)]
    if positive.size < 2:
        raise ContractError("insufficient_mri_intensity_support")
    lower, upper = np.percentile(positive, [1.0, 99.5])
    if not math.isfinite(lower) or not math.isfinite(upper) or upper <= lower:
        raise ContractError("invalid_mri_intensity_range")
    return np.clip((values - lower) / (upper - lower), 0, 1).astype(np.float32), {
        "method": "positive_voxel_percentile_clip", "lower_percentile": 1.0,
        "upper_percentile": 99.5, "lower": float(lower), "upper": float(upper),
        "derived_values_only_source_unchanged": True,
    }


def derive_tissue_support(volume, tumour_mask, *, threshold=0.15):
    """Exclude background while retaining tumour-connected surrounding tissue."""
    from scipy.ndimage import binary_fill_holes, label

    volume = np.asarray(volume, dtype=np.float64)
    tumour = np.asarray(tumour_mask, dtype=bool)
    if volume.ndim != 3 or volume.shape != tumour.shape or not np.isfinite(volume).all():
        raise ContractError("invalid_tissue_support_geometry")
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 < threshold < 1:
        raise ContractError("invalid_tissue_support_threshold")
    rough = (volume > threshold) | tumour
    labels, _ = label(rough, structure=np.ones((3, 3, 3), dtype=np.uint8))
    connected_labels = np.unique(labels[tumour])
    connected_labels = connected_labels[connected_labels > 0]
    support = binary_fill_holes(np.isin(labels, connected_labels)) | tumour
    if not np.all(support[tumour]) or not np.any(support):
        raise ContractError("invalid_tissue_support")
    return support, {
        "rule": "26_connected_components_of_normalized_mri_above_threshold_or_expert_tumour_mask",
        "normalized_intensity_threshold": float(threshold),
        "component_selection": "components_intersecting_expert_tumour_mask_then_fill_internal_holes",
        "status": "synthetic_geometry_prior_not_a_measured_tissue_segmentation",
        "support_voxels": int(support.sum()), "excluded_background_voxels": int((~support).sum()),
        "all_expert_tumour_voxels_retained": True,
    }


def load_geometry(mri_path, mask_path, *, margin=16):
    """Sample MRI onto the native isotropic mask grid through world coordinates."""
    if isinstance(margin, bool) or not isinstance(margin, int) or not 0 <= margin <= 64:
        raise ContractError("invalid_crop_margin")
    try:
        import nibabel as nib
        from scipy.ndimage import map_coordinates
    except ImportError as error:
        raise ContractError("nifti_dependencies_unavailable", "nibabel and scipy are required") from error
    mri_image = nib.load(str(mri_path))
    mask_image = nib.load(str(mask_path))
    mri = np.asanyarray(mri_image.dataobj).astype(np.float32)
    mask_values = np.asanyarray(mask_image.dataobj)
    if mri.ndim != 3 or mask_values.ndim != 3 or not np.isfinite(mri).all():
        raise ContractError("invalid_nifti_geometry")
    if not np.isfinite(mask_values).all() or np.min(mask_values) < 0 or np.max(mask_values) > 1:
        raise ContractError("invalid_tumour_mask")
    mask = mask_values > 0.5
    if not np.any(mask) or np.all(mask):
        raise ContractError("tumour_and_surrounding_tissue_required")
    mri_affine = np.asarray(mri_image.affine, dtype=np.float64)
    mask_affine = np.asarray(mask_image.affine, dtype=np.float64)
    if mri_affine.shape != (4, 4) or mask_affine.shape != (4, 4):
        raise ContractError("invalid_nifti_affine")
    zooms = np.asarray(mask_image.header.get_zooms()[:3], dtype=np.float64)
    if not np.allclose(zooms, zooms[0], rtol=0, atol=1e-6) or np.any(zooms <= 0):
        raise ContractError("isotropic_mask_grid_required_for_transport")
    tumour_ijk = np.argwhere(mask)
    lower = tumour_ijk.min(axis=0)
    upper = tumour_ijk.max(axis=0) + 1
    origin = np.maximum(lower - margin, 0)
    stop = np.minimum(upper + margin, mask.shape)
    crop_mask = mask[origin[0]:stop[0], origin[1]:stop[1], origin[2]:stop[2]]
    local_ijk = np.indices(crop_mask.shape, dtype=np.float64).reshape(3, -1).T
    full_mask_ijk = local_ijk + origin
    mask_to_mri = np.linalg.inv(mri_affine) @ mask_affine
    mri_ijk = _affine_point(mask_to_mri, full_mask_ijk)
    inside = np.all((mri_ijk >= 0) & (mri_ijk <= np.asarray(mri.shape) - 1), axis=1)
    if not np.all(inside):
        raise ContractError("mri_fov_does_not_cover_simulation_crop")
    sampled = map_coordinates(
        mri, mri_ijk.T, order=1, mode="constant", cval=0.0, prefilter=False,
    ).reshape(crop_mask.shape)
    normalised, normalization = _normalise_intensity(sampled)
    tissue_support, support_contract = derive_tissue_support(normalised, crop_mask)
    crop_affine = mask_affine.copy()
    crop_affine[:3, 3] = _affine_point(mask_affine, origin[None, :])[0]
    return {
        "mri": mri, "mask": mask, "volume": normalised, "crop_mask": crop_mask.astype(np.uint8),
        "tissue_support": tissue_support, "support_contract": support_contract,
        "mri_affine": mri_affine, "mask_affine": mask_affine, "crop_affine": crop_affine,
        "crop_origin": origin.astype(np.int16), "crop_shape": np.asarray(crop_mask.shape, dtype=np.int16),
        "mask_to_mri": mask_to_mri, "mri_zooms": np.asarray(mri_image.header.get_zooms()[:3]),
        "mask_zooms": zooms, "normalization": normalization,
        "tumour_bbox_origin": lower.astype(np.int16), "tumour_bbox_stop": upper.astype(np.int16),
        "tumour_voxels_full_mask": int(mask.sum()), "tumour_voxels_crop": int(crop_mask.sum()),
    }


def reference_priors(root=ROOT):
    path = Path(root) / "experiments/spatial-reference/priors.json"
    document = _json(path)
    priors = {}
    for row in document.get("targets", []):
        value = row.get("tumor_stroma_log2_ratio")
        if (row.get("gene") in GENE_PANEL and isinstance(value, (int, float))
                and not isinstance(value, bool) and math.isfinite(value)):
            priors[row["gene"]] = float(value)
    return priors, {
        "path": "experiments/spatial-reference/priors.json", "sha256": sha256_file(path),
        "source_url": document.get("source"), "role": "population_reference_transfer_prior_only",
        "patient_specific": False, "genes": sorted(priors),
    }


def deterministic_npz(arrays):
    """Build a byte-reproducible compressed NPZ without ZIP timestamps or objects."""
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name in sorted(arrays):
            buffer = io.BytesIO()
            np.lib.format.write_array(buffer, np.asarray(arrays[name]), allow_pickle=False)
            info = zipfile.ZipInfo(name + ".npy", date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, buffer.getvalue())
    return output.getvalue()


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


def _spot_ledger(sample, world_ras, world_lps):
    lines = []
    for index, ijk in enumerate(sample["voxel_ijk"]):
        record = {
            "spot_id": f"synthetic-spot-{index:06d}", "origin": "synthetic", "observed": False,
            "voxel_ijk": [int(value) for value in ijk],
            "world_ras_mm": [float(value) for value in world_ras[index]],
            "world_lps_mm": [float(value) for value in world_lps[index]],
            "tissue_support": True, "mri_intensity": float(sample["mri_intensity"][index]),
            "dominant_compartment": str(sample["dominant_compartment"][index]),
            "tumour_fraction": float(sample["tumour_fraction"][index]),
            "necrotic_fraction": float(sample["necrotic_fraction"][index]),
            "hypoxia": float(sample["hypoxia"][index]),
            "oxygen": float(sample["oxygen"][index]),
            "library_size": int(sample["library_size"][index]),
            "expected_library_size": float(sample["expected_library_size"][index]),
            "counts": {gene: int(sample["counts"][index, gene_index])
                       for gene_index, gene in enumerate(GENE_PANEL)},
            "clinical_release": False,
        }
        lines.append(json.dumps(record, sort_keys=True, allow_nan=False))
    return ("\n".join(lines) + "\n").encode("utf-8")


def _display_mask_slice(geometry, slice_index):
    shape = geometry["mri"].shape
    i, j = np.indices(shape[:2], dtype=np.float64)
    ijk = np.stack((i.ravel(), j.ravel(), np.full(i.size, slice_index)), axis=1)
    mri_to_mask = np.linalg.inv(geometry["mask_affine"]) @ geometry["mri_affine"]
    mask_ijk = _affine_point(mri_to_mask, ijk)
    nearest = np.rint(mask_ijk).astype(np.int64)
    valid = np.all((nearest >= 0) & (nearest <= np.asarray(geometry["mask"].shape) - 1), axis=1)
    values = np.zeros(len(nearest), dtype=bool)
    values[valid] = geometry["mask"][tuple(nearest[valid].T)]
    return values.reshape(shape[:2]).T


def _display_crop_support_slice(geometry, slice_index):
    """Map support onto the displayed slice; never alter the background MRI."""
    shape = geometry["mri"].shape
    i, j = np.indices(shape[:2], dtype=np.float64)
    ijk = np.stack((i.ravel(), j.ravel(), np.full(i.size, slice_index)), axis=1)
    mri_to_crop = np.linalg.inv(geometry["crop_affine"]) @ geometry["mri_affine"]
    crop_ijk = _affine_point(mri_to_crop, ijk)
    nearest = np.rint(crop_ijk).astype(np.int64)
    valid = np.all((nearest >= 0) & (nearest <= np.asarray(geometry["crop_mask"].shape) - 1), axis=1)
    values = np.zeros(len(nearest), dtype=bool)
    values[valid] = geometry["tissue_support"][tuple(nearest[valid].T)]
    return values.reshape(shape[:2]).T


def render_overlay(geometry, sample, *, selected_gene="MKI67", slab_mm=4.0):
    """Project synthetic spots onto an untouched original MRI axis-2 slice."""
    if selected_gene not in GENE_PANEL:
        raise ContractError("unknown_display_gene", selected_gene)
    if isinstance(slab_mm, bool) or not isinstance(slab_mm, (int, float)) or not math.isfinite(slab_mm) or slab_mm <= 0:
        raise ContractError("invalid_display_slab")
    cache = ROOT / ".tmp/matplotlib"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.lines import Line2D
    except ImportError as error:
        raise ContractError("plotting_dependencies_unavailable", "matplotlib is required") from error
    world = sample["world_ras_mm"]
    mri_ijk = _affine_point(np.linalg.inv(geometry["mri_affine"]), world)
    tumour_ijk = np.argwhere(geometry["mask"])
    tumour_mri = _affine_point(geometry["mask_to_mri"], tumour_ijk)
    slice_index = int(np.clip(np.rint(np.median(tumour_mri[:, 2])), 0, geometry["mri"].shape[2] - 1))
    half_width = slab_mm / (2 * float(geometry["mri_zooms"][2]))
    slab = np.abs(mri_ijk[:, 2] - slice_index) <= half_width
    if not np.any(slab):
        raise ContractError("no_spots_in_display_slab")
    slab_points = mri_ijk[slab]
    support_slice = _display_crop_support_slice(geometry, slice_index)
    pixels = np.rint(slab_points[:, :2]).astype(np.int64)
    if np.any(pixels < 0) or np.any(pixels >= np.asarray(geometry["mri"].shape[:2])):
        raise ContractError("display_spot_outside_mri_fov")
    background = geometry["mri"][:, :, slice_index].T
    mask_slice = _display_mask_slice(geometry, slice_index)
    normalization = geometry["normalization"]
    display_threshold = (normalization["lower"] + geometry["support_contract"]["normalized_intensity_threshold"]
                         * (normalization["upper"] - normalization["lower"]))
    # background is transposed to [j, i]; scatter x=i and y=j must match it.
    displayed_intensity = background[pixels[:, 0], pixels[:, 1]]
    supported = (support_slice[pixels[:, 0], pixels[:, 1]]
                 & ((displayed_intensity > display_threshold) | mask_slice[pixels[:, 0], pixels[:, 1]]))
    selected = np.flatnonzero(slab)[supported]
    if not len(selected):
        raise ContractError("no_tissue_supported_spots_in_display_slab")
    points = mri_ijk[selected]
    counts = sample["counts"][selected, GENE_PANEL.index(selected_gene)]
    positive_background = background[background > 0]
    vmax = float(np.percentile(positive_background, 99.5)) if positive_background.size else float(background.max())
    figure, axes = plt.subplots(1, 2, figsize=(13, 6.8), facecolor="#10151c")
    for axis in axes:
        axis.set_facecolor("#10151c")
        axis.imshow(background, cmap="gray", vmin=0, vmax=max(vmax, 1e-8), origin="upper")
        if mask_slice.any() and not mask_slice.all():
            axis.contour(mask_slice.astype(float), levels=[0.5], colors=["#5eead4"], linewidths=1.0)
        axis.set_xticks([])
        axis.set_yticks([])
    axes[0].set_title("Original measured MRI — unchanged", color="white", fontsize=13)
    axes[1].set_title("SYNTHETIC spatial RNA — NOT MEASURED", color="#fde68a", fontsize=13, fontweight="bold")
    displayed = np.log1p(counts.astype(float))
    positive = counts > 0
    upper = max(float(np.percentile(displayed[positive], 95)) if positive.any() else 1.0, 1e-8)
    scatter = axes[1].scatter(
        points[positive, 0], points[positive, 1], c=displayed[positive], cmap="plasma",
        vmin=0, vmax=upper, s=34, alpha=0.88, edgecolors="white", linewidths=0.25,
    )
    if np.any(~positive):
        axes[1].scatter(points[~positive, 0], points[~positive, 1], facecolors="none",
                        edgecolors="#67e8f9", s=38, linewidths=1.0, label="synthetic zero count")
    colorbar = figure.colorbar(scatter, ax=axes[1], fraction=0.046, pad=0.03)
    colorbar.set_label(f"log1p synthetic {selected_gene} counts / spot", color="white")
    colorbar.ax.yaxis.set_tick_params(color="white", labelcolor="white")
    colorbar.outline.set_edgecolor("white")
    axes[1].legend(handles=[Line2D([0], [0], marker="o", color="none", markerfacecolor="none",
                                   markeredgecolor="#67e8f9", label="zero synthetic count; no marker = no synthetic spot")],
                   loc="lower right", fontsize=8, framealpha=0.75)
    figure.suptitle("I-SPY1 geometry + simulated RNA | observed transcriptomes = 0",
                    color="white", fontsize=14, y=0.98)
    figure.text(0.5, 0.02,
                f"MRI axis 2, slice {slice_index}; {slab_mm:g} mm slab; slice support required; "
                f"{len(points)} displayed synthetic spots. No spatial interpolation or clinical claim.",
                ha="center", color="#cbd5e1", fontsize=9)
    output = io.BytesIO()
    figure.savefig(output, format="png", dpi=150, bbox_inches="tight", facecolor=figure.get_facecolor(),
                   metadata={"Software": SCHEMA})
    plt.close(figure)
    return output.getvalue(), {
        "source_axis": 2, "source_slice": slice_index, "projection_slab_mm": float(slab_mm),
        "selected_gene": selected_gene, "slab_candidate_spots": int(slab.sum()),
        "displayed_spots": len(selected),
        "excluded_display_background_spots": int(slab.sum()) - len(selected),
        "displayed_zero_count_spots": int((counts == 0).sum()),
        "background": "original_measured_mri_voxels_no_resampling_for_display",
        "display_array_order": "mri_transposed_to_j_i_scatter_x_i_y_j",
        "display_support": "native_crop_support_mapped_to_displayed_mri_slice_via_world_affines",
        "display_intensity_threshold": float(display_threshold),
        "display_rule": "slice_support_and_intensity_above_crop_threshold_or_expert_tumour_mask",
        "mask_display": "world_affine_nearest_neighbour_expert_mask_contour",
        "synthetic_spots_only": True, "evidence_inflated": False,
        "zero_and_unavailable_visually_distinct": True,
    }


def _seed(value, source_sha256):
    if value is None:
        return int(source_sha256[:15], 16)
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < 2**63:
        raise ContractError("invalid_seed")
    return value


def generate_synthetic_st(*, root=ROOT, case_id="ISPY1_1002", output_dir=None,
                          seed=None, margin=16, transport_steps=240, spot_stride=(4, 4, 4),
                          library_size=1200, dispersion=18.0, progression_fraction=0.5,
                          selected_gene="MKI67", slab_mm=4.0, regulatory_effects=(),
                          structural_hypotheses=()):
    """Generate one resumable synthetic-ST package without modifying either NIfTI."""
    root = Path(root)
    case_id = _case(case_id)
    output_dir = Path(output_dir) if output_dir is not None else OUT / case_id
    paths = source_paths(root, case_id)
    geometry = load_geometry(paths["mri"]["path"], paths["mask"]["path"], margin=margin)
    seed = _seed(seed, paths["mri"]["sha256"])
    voxel_size_um = float(geometry["mask_zooms"][0] * 1000)
    parameters = TransportParameters(voxel_size_um=voxel_size_um, steps=transport_steps)
    tissue = derive_tissue_fields(geometry["volume"], geometry["crop_mask"], seed=seed, parameters=parameters)
    transport = solve_transport(tissue, parameters, steps=transport_steps)
    priors, reference = reference_priors(root)
    expression = biochemical_log2_changes(
        tissue, transport, genes=GENE_PANEL, progression_fraction=progression_fraction,
        spatial_priors=priors, regulatory_effects=regulatory_effects,
        structural_hypotheses=structural_hypotheses,
    )
    sample = sample_spatial_counts(
        tissue, transport, expression["log2_changes"], genes=GENE_PANEL,
        seed=seed ^ 0x5A17, spot_stride=spot_stride, voxel_size_um=voxel_size_um,
        library_size=library_size, dispersion=dispersion,
    )
    candidate_spots = len(sample["counts"])
    candidate_ijk = sample["voxel_zyx"]
    keep = geometry["tissue_support"][tuple(candidate_ijk.T)]
    if not np.any(keep):
        raise ContractError("no_tissue_supported_spots")
    for key, value in list(sample.items()):
        if isinstance(value, np.ndarray) and value.ndim > 0 and value.shape[0] == candidate_spots:
            sample[key] = value[keep]
    sample["voxel_ijk"] = sample.pop("voxel_zyx").astype(np.int16)
    sample.pop("coordinates_um")  # Legacy isotropic coordinates are not NIfTI world coordinates.
    sample["tissue_support"] = np.ones(len(sample["counts"]), dtype=bool)
    sample["mri_intensity"] = geometry["volume"][tuple(sample["voxel_ijk"].T)]
    sample["crop_origin_ijk"] = geometry["crop_origin"]
    full_ijk = sample["voxel_ijk"] + geometry["crop_origin"]
    sample["full_mask_voxel_ijk"] = full_ijk.astype(np.int16)
    world_ras = _affine_point(geometry["crop_affine"], sample["voxel_ijk"])
    sample["world_ras_mm"] = world_ras.astype(np.float64)
    sample["world_lps_mm"] = (world_ras @ LPS_FROM_RAS.T).astype(np.float64)
    overlay, display = render_overlay(geometry, sample, selected_gene=selected_gene, slab_mm=slab_mm)
    ledger = _spot_ledger(sample, sample["world_ras_mm"], sample["world_lps_mm"])
    arrays = {
        "schema": np.array(SCHEMA), "case_id": np.array(case_id), "genes": np.array(GENE_PANEL),
        "counts": sample["counts"], "voxel_ijk": sample["voxel_ijk"],
        "full_mask_voxel_ijk": sample["full_mask_voxel_ijk"],
        "crop_origin_ijk": geometry["crop_origin"], "crop_affine_ras_mm": geometry["crop_affine"],
        "world_ras_mm": sample["world_ras_mm"], "world_lps_mm": sample["world_lps_mm"],
        "library_size": sample["library_size"], "expected_library_size": sample["expected_library_size"],
        "rna_integrity": sample["rna_integrity"], "oxygen": sample["oxygen"],
        "tumour_fraction": sample["tumour_fraction"], "necrotic_fraction": sample["necrotic_fraction"],
        "hypoxia": sample["hypoxia"], "dominant_compartment": sample["dominant_compartment"],
        "tissue_support": sample["tissue_support"], "mri_intensity": sample["mri_intensity"],
        "synthetic": np.array(True), "observed": np.array(False), "clinical_release": np.array(False),
    }
    payloads = {
        "spatial-counts.npz": deterministic_npz(arrays),
        "spots.jsonl": ledger,
        "mri-spatial-overlay.png": overlay,
    }
    writes = {name: _atomic_write_once(output_dir / name, payload) for name, payload in payloads.items()}
    model = model_contract(parameters, library_size=library_size, dispersion=dispersion)
    if seed != int(paths["mri"]["sha256"][:15], 16):
        model["geometry_priors"]["geometry_seed"] = "caller_supplied_seed_recorded_in_manifest"
    manifest = {
        "schema_version": SCHEMA, "artifact_id": f"ispy1-synthetic-st-{case_id.lower()}-v1",
        "created_at": FIXTURE_TIME, "status": "synthetic_fixture",
        "producing_code_commit": REVIEWED_COMMIT, "working_tree_implementation": True,
        "implementation_sha256": sha256_file(Path(__file__).resolve()),
        "seed": seed, "numerical_precision": "float64_transport_float32_expression_uint32_counts",
        "case_id": case_id,
        "origins": {
            "mri": "measured", "tumour_mask": "expert_annotation",
            "spatial_transcriptomics": "synthetic", "reference_prior": "reference_transfer",
        },
        "synthetic": True, "synthetic_person": False, "observed": False,
        "patient_data_used": True, "derived_from_deidentified_mri": True,
        "eligible_tasks": ["simulation", "software_fixture"], "eligible_for_training": False,
        "observed_transcriptomes": 0, "biological_validation": "not_run",
        "clinical_release": False,
        "source_mri": {key: value for key, value in paths["mri"].items() if key != "path"},
        "source_mask": {key: value for key, value in paths["mask"].items() if key != "path"},
        "source_descriptor": paths["descriptor"], "source_files_modified": False,
        "source_nifti": {
            "array_order": "ijk", "world_frame": "RAS+", "world_units": "mm",
            "mri_shape": list(geometry["mri"].shape), "mask_shape": list(geometry["mask"].shape),
            "mri_affine": geometry["mri_affine"].tolist(), "mask_affine": geometry["mask_affine"].tolist(),
            "mri_zooms_mm": geometry["mri_zooms"].tolist(), "mask_zooms_mm": geometry["mask_zooms"].tolist(),
        },
        "derived_geometry": {
            "crop_origin_ijk": geometry["crop_origin"].tolist(),
            "crop_shape_ijk": geometry["crop_shape"].tolist(),
            "crop_affine_ras_mm": geometry["crop_affine"].tolist(),
            "tumour_bbox_origin_ijk": geometry["tumour_bbox_origin"].tolist(),
            "tumour_bbox_stop_ijk_exclusive": geometry["tumour_bbox_stop"].tolist(),
            "margin_voxels": margin, "mri_sampling": "trilinear_on_native_mask_grid_via_world_affines",
            "tumour_mask_sampling": "native_mask_cropped_without_resampling",
            "normalization": geometry["normalization"],
            "tissue_support": geometry["support_contract"],
            "mask_to_mri_ijk": geometry["mask_to_mri"].tolist(),
            "surrounding_tissue_included": True,
            "tumour_voxels_full_mask": geometry["tumour_voxels_full_mask"],
            "tumour_voxels_crop": geometry["tumour_voxels_crop"],
        },
        "assay": {
            "representation": "synthetic_sparse_3d_spots_not_a_real_assay",
            "spot_stride_ijk": list(spot_stride), "spot_spacing_mm": (np.asarray(spot_stride) * geometry["mask_zooms"]).tolist(),
            "library_size": library_size, "dispersion": dispersion,
            "count_units": "synthetic_negative_binomial_rna_counts",
            "allele_readout": "not_simulated", "raw_reads_available": False,
        },
        "spots": len(sample["counts"]), "candidate_spots": candidate_spots,
        "excluded_background_spots": candidate_spots - len(sample["counts"]),
        "genes": list(GENE_PANEL), "gene_count": len(GENE_PANEL),
        "total_synthetic_counts": int(sample["counts"].sum(dtype=np.uint64)),
        "spots_with_zero_total_counts": int((sample["library_size"] == 0).sum()),
        "model": model, "transport": {
            "steps": int(transport["steps"]), "dt_s": float(transport["dt_s"]),
            "simulated_seconds": float(transport["simulated_seconds"]),
            "drug_exposed": False, "voxel_size_um": voxel_size_um,
        },
        "progression_fraction_scenario": progression_fraction,
        "reference_prior": reference,
        "evidence_audit": expression["evidence_audit"],
        "accepted_regulatory_effects": expression["accepted_regulatory_effects"],
        "accepted_structural_hypotheses": expression["accepted_structural_hypotheses"],
        "display": display,
        **dependency_receipt({
            "mri": paths["mri"]["sha256"], "mask": paths["mask"]["sha256"],
            "reference_prior": reference["sha256"], "implementation": sha256_file(Path(__file__).resolve()),
        }),
        "artifacts": {
            name: {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}
            for name, payload in payloads.items()
        },
        "scientific": {
            "measurement_status": "synthetic_only", "prediction_status": "not_applicable",
            "validation_status": "software_and_numerical_fixtures_only",
            "real_matched_holdout": "blocked", "biological_validation": "not_run",
            "patient_specific_transcriptome_claim": False, "clinical_release": False,
        },
        "resource_use": {"paid_api_calls": 0, "remote_gpu_jobs": 0, "training_jobs": 0,
                         "large_downloads": 0, "folding_jobs": 0},
    }
    result = export_artifact(output_dir / "manifest.json", manifest)
    writes["manifest.json"] = result["status"]
    verification = verify_export(output_dir, root=root)
    return {
        "status": "synthetic_fixture_verified", "case_id": case_id,
        "output_dir": str(output_dir.resolve()), "writes": writes,
        "artifact_sha256": result["artifact"]["artifact_sha256"],
        "spots": len(sample["counts"]), "genes": len(GENE_PANEL),
        "displayed_spots": display["displayed_spots"], "source_files_modified": False,
        "verification": verification, "clinical_release": False,
    }


def verify_export(output_dir, *, root=ROOT):
    """Reimport every output and recheck coordinates, hashes and source immutability."""
    root = Path(root)
    output_dir = Path(output_dir)
    manifest = reimport_artifact(output_dir / "manifest.json")
    if manifest.get("schema_version") != SCHEMA or manifest.get("observed") is not False:
        raise ContractError("invalid_synthetic_st_manifest")
    for name, declared in manifest["artifacts"].items():
        path = output_dir / name
        if not path.is_file() or sha256_file(path) != declared["sha256"]:
            raise ContractError("artifact_hash_mismatch", name)
    for field in ("source_mri", "source_mask"):
        source = manifest[field]
        if sha256_file(root / source["relative"]) != source["sha256"]:
            raise ContractError("source_hash_mismatch", source["relative"])
    with np.load(output_dir / "spatial-counts.npz", allow_pickle=False) as data:
        if str(data["schema"]) != SCHEMA or bool(data["observed"]) or bool(data["clinical_release"]):
            raise ContractError("invalid_synthetic_st_arrays")
        counts = data["counts"]
        coordinates = data["voxel_ijk"]
        crop_shape = np.asarray(manifest["derived_geometry"]["crop_shape_ijk"], dtype=np.int64)
        support = data["tissue_support"]
        if (counts.ndim != 2 or coordinates.shape != (len(counts), 3)
                or counts.shape[1] != len(data["genes"]) or np.any(counts < 0)
                or not np.issubdtype(coordinates.dtype, np.integer)
                or crop_shape.shape != (3,) or np.any(crop_shape <= 0)
                or np.any(coordinates < 0) or np.any(coordinates >= crop_shape)):
            raise ContractError("invalid_spatial_count_matrix")
        if support.shape != (len(counts),) or not np.all(support.astype(bool)):
            raise ContractError("invalid_tissue_support")
        if (manifest.get("spots") != len(counts)
                or manifest.get("candidate_spots") - manifest.get("excluded_background_spots") != len(counts)
                or manifest.get("excluded_background_spots") < 0):
            raise ContractError("spot_ledger_mismatch")
        display = manifest["display"]
        if (display["slab_candidate_spots"] - display["excluded_display_background_spots"]
                != display["displayed_spots"] or display["excluded_display_background_spots"] < 0):
            raise ContractError("display_spot_mismatch")
        expected_ras = _affine_point(data["crop_affine_ras_mm"], coordinates)
        expected_lps = expected_ras @ LPS_FROM_RAS.T
        if not np.allclose(data["world_ras_mm"], expected_ras, rtol=0, atol=1e-8):
            raise ContractError("world_coordinate_mismatch")
        if not np.allclose(data["world_lps_mm"], expected_lps, rtol=0, atol=1e-8):
            raise ContractError("world_coordinate_mismatch")
        if not np.array_equal(data["library_size"], counts.sum(axis=1, dtype=np.uint32)):
            raise ContractError("library_size_mismatch")
        if not np.array_equal(data["full_mask_voxel_ijk"], coordinates + data["crop_origin_ijk"]):
            raise ContractError("crop_coordinate_mismatch")
    ledger_rows = [line for line in (output_dir / "spots.jsonl").read_text(encoding="utf-8").splitlines() if line]
    if len(ledger_rows) != manifest["spots"]:
        raise ContractError("spot_ledger_mismatch")
    for line in ledger_rows:
        row = json.loads(line)
        if row.get("origin") != "synthetic" or row.get("observed") is not False or row.get("clinical_release") is not False:
            raise ContractError("spot_provenance_mismatch")
    if not (output_dir / "mri-spatial-overlay.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
        raise ContractError("invalid_overlay")
    return {
        "status": "verified", "manifest_reimported": True, "artifact_hashes_verified": True,
        "source_hashes_verified": True, "world_coordinates_verified": True,
        "library_sizes_verified": True, "spot_ledger_rows": len(ledger_rows),
        "observed_transcriptomes": 0, "biological_validation": "not_run", "clinical_release": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--case", default="ISPY1_1002")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--margin", type=int, default=16)
    parser.add_argument("--transport-steps", type=int, default=240)
    parser.add_argument("--spot-stride", type=int, nargs=3, default=(4, 4, 4))
    parser.add_argument("--library-size", type=int, default=1200)
    parser.add_argument("--dispersion", type=float, default=18.0)
    parser.add_argument("--gene", default="MKI67")
    parser.add_argument("--slab-mm", type=float, default=4.0)
    parser.add_argument("--verify", action="store_true")
    arguments = parser.parse_args(argv)
    output = arguments.output or arguments.workspace / "experiments/ispy1-spatial-mri" / arguments.case
    if arguments.verify:
        result = verify_export(output, root=arguments.workspace)
    else:
        result = generate_synthetic_st(
            root=arguments.workspace, case_id=arguments.case, output_dir=output,
            seed=arguments.seed, margin=arguments.margin, transport_steps=arguments.transport_steps,
            spot_stride=tuple(arguments.spot_stride), library_size=arguments.library_size,
            dispersion=arguments.dispersion, selected_gene=arguments.gene, slab_mm=arguments.slab_mm,
        )
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
