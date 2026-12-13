"""Physical spatial-assay registration with explicit support and uncertainty.

Known-transform fixtures check geometry only. They do not establish anatomical
correspondence, real landmark accuracy or measured three-dimensional extent.
"""
from __future__ import annotations

import math

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError, sha256_json

SCHEMA_VERSION = "talos.spatial-mri.registration.v1"
FRAMES = {"LPS", "RAS"}
ORDERS = {"xyz": (0, 1, 2), "zyx": (2, 1, 0)}
FRAME_CHANGE = {"LPS": {"LPS": np.eye(3), "RAS": np.diag([-1.0, -1.0, 1.0])},
                "RAS": {"RAS": np.eye(3), "LPS": np.diag([-1.0, -1.0, 1.0])}}


def _points(points):
    array = np.asarray(points, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3 or not np.isfinite(array).all():
        raise ContractError("invalid_physical_points")
    return array


def _matrix(matrix):
    array = np.asarray(matrix)
    if np.iscomplexobj(array):
        raise ContractError("invalid_affine")
    array = np.asarray(matrix, dtype=np.float64)
    if (array.shape != (4, 4) or not np.isfinite(array).all()
            or not np.allclose(array[3], [0, 0, 0, 1], atol=1e-12)
            or abs(np.linalg.det(array[:3, :3])) < 1e-12):
        raise ContractError("invalid_affine")
    return array


def physical_points_to_mm(points, units):
    """Convert declared physical units; never infer units from magnitude."""
    factors = {"mm": 1.0, "um": 1e-3, "µm": 1e-3, "m": 1e3}
    if units not in factors:
        raise ContractError("unknown_physical_units")
    return _points(points) * factors[units]


def convert_frame(points_mm, source_frame, target_frame):
    if source_frame not in FRAMES or target_frame not in FRAMES:
        raise ContractError("unknown_world_frame")
    return _points(points_mm) @ FRAME_CHANGE[source_frame][target_frame].T


def voxel_to_world(indices, affine_xyz, *, array_order="zyx"):
    if array_order not in ORDERS:
        raise ContractError("unsupported_array_order")
    points = _points(indices)
    xyz = points[:, ORDERS[array_order]]
    homogeneous = np.column_stack([xyz, np.ones(len(xyz))])
    return (homogeneous @ _matrix(affine_xyz).T)[:, :3]


def world_to_voxel(points_mm, affine_xyz, *, array_order="zyx"):
    if array_order not in ORDERS:
        raise ContractError("unsupported_array_order")
    homogeneous = np.column_stack([_points(points_mm), np.ones(len(points_mm))])
    xyz = (homogeneous @ np.linalg.inv(_matrix(affine_xyz)).T)[:, :3]
    inverse_order = np.argsort(ORDERS[array_order])
    return xyz[:, inverse_order]


def make_transform(matrix, *, source_frame, target_frame, transform_id="transform-1",
                   source_units="mm", target_units="mm"):
    if source_frame not in FRAMES or target_frame not in FRAMES:
        raise ContractError("unknown_world_frame")
    array = _matrix(matrix)
    if source_units != "mm" or target_units != "mm":
        raise ContractError("convert_units_before_affine")
    result = {
        "schema_version": SCHEMA_VERSION, "transform_id": transform_id,
        "source_frame": source_frame, "target_frame": target_frame,
        "source_units": source_units, "target_units": target_units,
        "matrix": array.tolist(), "direction": "source_to_target",
        "affine_sha256": sha256_json(array.tolist()), "clinical_release": False,
    }
    return result


def apply_transform(points_mm, transform, *, inverse=False):
    if not isinstance(transform, dict):
        raise ContractError("invalid_transform")
    if transform.get("source_frame") not in FRAMES or transform.get("target_frame") not in FRAMES:
        raise ContractError("unknown_world_frame")
    if transform.get("source_units") != "mm" or transform.get("target_units") != "mm":
        raise ContractError("convert_units_before_affine")
    matrix = _matrix(transform.get("matrix"))
    if inverse:
        matrix = np.linalg.inv(matrix)
    homogeneous = np.column_stack([_points(points_mm), np.ones(len(points_mm))])
    return (homogeneous @ matrix.T)[:, :3]


def section_geometry(metadata):
    """Normalize a finite oriented slab, retaining a missing-depth failure."""
    if not isinstance(metadata, dict):
        raise ContractError("invalid_section")
    if (thickness_mm := metadata.get("thickness_mm")) is None:
        if metadata.get("thickness_um") is None:
            raise ContractError("missing_depth")
        thickness_mm = physical_points_to_mm([[metadata["thickness_um"], 0, 0]], "um")[0, 0]
    center = _points([metadata.get("center_mm")])[0]
    normal = _points([metadata.get("normal_mm")])[0]
    norm = np.linalg.norm(normal)
    if norm == 0 or not math.isfinite(thickness_mm) or thickness_mm <= 0:
        raise ContractError("invalid_section_geometry")
    normal = normal / norm
    if metadata.get("footprint_uv_mm") is not None:
        u = _points([metadata.get("u_mm")])[0]
        v = _points([metadata.get("v_mm")])[0]
        if (np.linalg.norm(u) == 0 or np.linalg.norm(v) == 0
                or abs(np.dot(u, normal)) > 1e-8 or abs(np.dot(v, normal)) > 1e-8
                or abs(np.dot(u, v)) > 1e-8):
            raise ContractError("invalid_section_basis")
        polygon = np.asarray(metadata["footprint_uv_mm"], dtype=np.float64)
        if polygon.ndim != 2 or polygon.shape[0] < 3 or polygon.shape[1] != 2 or not np.isfinite(polygon).all():
            raise ContractError("invalid_section_footprint")
    else:
        u = v = None
        polygon = None
    return {"center_mm": center, "normal_mm": normal, "thickness_mm": float(thickness_mm),
            "u_mm": u, "v_mm": v, "footprint_uv_mm": polygon}


def _inside_polygon(points, polygon):
    """Vectorized ray crossing, with boundary samples considered supported."""
    x, y = points[:, 0], points[:, 1]
    inside = np.zeros(len(points), dtype=bool)
    for index in range(len(polygon)):
        a, b = polygon[index], polygon[(index + 1) % len(polygon)]
        dx, dy = b - a
        if abs(dx) > 1e-14:
            boundary = ((np.abs((x - a[0]) * dy - (y - a[1]) * dx) < 1e-10)
                        & ((x - a[0]) * (x - b[0]) + (y - a[1]) * (y - b[1]) <= 1e-10))
        else:
            boundary = ((np.abs(x - a[0]) < 1e-10) & (abs(dy) > 1e-14)
                        & ((y - a[1]) * (y - b[1]) <= 1e-10))
        crosses = ((a[1] > y) != (b[1] > y)) & (x < dx * (y - a[1]) / (dy + 1e-300) + a[0])
        inside |= boundary
        inside ^= crosses
    return inside


def section_voxel_support(metadata, voxel_affine_xyz, shape, *, array_order="zyx", subdivisions=4):
    """Deterministic subvoxel integration of a section slab and its footprint.

    Returned fractions describe geometric support, not molecular completeness.
    Missing material is not renormalized away or extended into adjacent sections.
    """
    section = section_geometry(metadata)
    if (len(shape) != 3 or any(isinstance(value, bool) or not isinstance(value, int) or value < 1
                               for value in shape)):
        raise ContractError("invalid_grid_shape")
    if isinstance(subdivisions, bool) or not isinstance(subdivisions, int) or not 1 <= subdivisions <= 16:
        raise ContractError("invalid_subdivisions")
    local = (np.arange(subdivisions, dtype=np.float64) + 0.5) / subdivisions - 0.5
    result = np.zeros(shape, dtype=np.float64)
    # Chunk over the first array axis to bound temporary coordinate memory.
    for first in range(shape[0]):
        second, third = np.meshgrid(np.arange(shape[1]), np.arange(shape[2]), indexing="ij")
        grid = np.column_stack([np.full(second.size, first), second.ravel(), third.ravel()])
        samples = (grid[:, None, :] + np.stack(np.meshgrid(local, local, local, indexing="ij"), axis=-1)
                   .reshape(-1, 3)[None, :, :])
        flat = samples.reshape(-1, 3)
        world = voxel_to_world(flat, voxel_affine_xyz, array_order=array_order)
        distances = (world - section["center_mm"]) @ section["normal_mm"]
        mask = np.abs(distances) <= section["thickness_mm"] / 2 + 1e-12
        if section["footprint_uv_mm"] is not None:
            relative = world - section["center_mm"]
            uv = np.column_stack([relative @ section["u_mm"], relative @ section["v_mm"]])
            mask &= _inside_polygon(uv, section["footprint_uv_mm"])
        result[first] = mask.reshape(shape[1], shape[2], -1).mean(axis=-1)
    return result


def validate_molecular_weights(weights):
    array = np.asarray(weights)
    if np.iscomplexobj(array):
        raise ContractError("invalid_molecular_weights", "complex MRI PSF is not a molecular operator")
    try:
        array = np.asarray(weights, dtype=np.float64)
    except (TypeError, ValueError) as error:
        raise ContractError("invalid_molecular_weights") from error
    if array.ndim != 2 or not np.isfinite(array).all() or np.any(array < 0):
        raise ContractError("invalid_molecular_weights", "molecular weights must be finite, real and nonnegative")
    if np.any(array.sum(axis=1) > 1 + 1e-9):
        raise ContractError("invalid_molecular_weights", "source support cannot exceed its physical footprint")
    return array


def transport_counts(counts, weights):
    """Transport extensive counts conservatively; unassigned support is reported."""
    counts = np.asarray(counts, dtype=np.float64)
    weights = validate_molecular_weights(weights)
    if counts.ndim != 1 or len(counts) != weights.shape[0] or not np.isfinite(counts).all() or np.any(counts < 0):
        raise ContractError("invalid_molecular_counts")
    transported = weights.T @ counts
    source_total = float(counts.sum())
    retained = float(transported.sum())
    return {
        "values": transported, "quantity": "count", "source_total": source_total,
        "retained_total": retained, "unassigned_total": source_total - retained,
        "retained_fraction": retained / source_total if source_total else None,
        "support": weights.sum(axis=0), "conservative": True,
    }


def interpolate_intensive(values, weights):
    """Interpolate concentrations/fractions without multiplying by a Jacobian."""
    values = np.asarray(values, dtype=np.float64)
    weights = validate_molecular_weights(weights)
    if values.ndim != 1 or len(values) != weights.shape[0] or not np.isfinite(values).all():
        raise ContractError("invalid_intensive_values")
    denominator = weights.sum(axis=0)
    available = denominator > 0
    result = np.full(weights.shape[1], np.nan)
    np.divide(weights.T @ values, denominator, out=result, where=available)
    return {"values": result, "available": available, "weights_sum": denominator,
            "quantity": "intensive", "uncovered_support": 1 - np.minimum(denominator, 1)}


def landmark_qc(fit_landmarks, test_landmarks, transform, *, error_budget_mm,
                origin="synthetic", independent_annotations=False):
    """Evaluate disjoint physical landmarks; synthetic fixtures cannot pass REG-10."""
    if (isinstance(error_budget_mm, bool) or not isinstance(error_budget_mm, (int, float))
            or not math.isfinite(error_budget_mm) or error_budget_mm <= 0):
        raise ContractError("invalid_registration_error_budget")
    fit_ids = {row.get("landmark_id") for row in fit_landmarks}
    test_ids = {row.get("landmark_id") for row in test_landmarks}
    if None in fit_ids | test_ids or fit_ids & test_ids:
        raise ContractError("contaminated_landmark_evaluation")
    if not test_landmarks:
        raise ContractError("missing_held_out_landmarks")
    source = _points([row["source_mm"] for row in test_landmarks])
    target = _points([row["target_mm"] for row in test_landmarks])
    errors = np.linalg.norm(apply_transform(source, transform) - target, axis=1)
    independent = origin == "measured" and independent_annotations is True
    within_budget = bool(np.all(errors <= error_budget_mm))
    return {
        "schema_version": SCHEMA_VERSION, "landmark_ids": sorted(test_ids),
        "fit_landmarks_disjoint": True, "origin": origin,
        "errors_mm": errors.tolist(), "rms_mm": float(np.sqrt(np.mean(errors ** 2))),
        "max_mm": float(errors.max()), "error_budget_mm": float(error_budget_mm),
        "within_engineering_budget": within_budget,
        "independent_registration_pass": independent and within_budget,
        "status": "passed" if independent and within_budget else "failed" if independent else "engineering_only",
        "reason": None if independent else "real_independent_landmarks_required",
        "clinical_release": False,
    }


def deformation_qc(jacobian_determinants, *, mirrored=False, depth_known=True,
                   overlap_fraction=1.0, missing_tissue_preserved=True):
    jacobians = np.asarray(jacobian_determinants, dtype=np.float64)
    reasons = []
    if jacobians.size == 0 or not np.isfinite(jacobians).all() or np.any(jacobians <= 0):
        reasons.append("folded_deformation")
    if mirrored:
        reasons.append("mirrored_section")
    if not depth_known:
        reasons.append("missing_depth")
    if not 0 < overlap_fraction <= 1:
        reasons.append("non_overlap" if overlap_fraction == 0 else "invalid_overlap")
    if not missing_tissue_preserved:
        reasons.append("missing_tissue_not_preserved")
    return {"status": "available" if not reasons else "unavailable", "qc_pass": not reasons,
            "reasons": reasons, "alternatives_required": "mirrored_section" in reasons,
            "clinical_release": False}


def geometric_uncertainty(point_mm, transforms, *, compartment_samples=None):
    """Propagate placement alternatives rather than displaying one confident warp."""
    positions = np.stack([apply_transform([point_mm], transform)[0] for transform in transforms])
    if len(positions) < 2:
        raise ContractError("transform_ensemble_required")
    result = {"sample_count": len(positions), "positions_mm": positions.tolist(),
              "position_sd_mm": positions.std(axis=0, ddof=1).tolist(),
              "rms_spread_mm": float(np.sqrt(np.mean(np.sum((positions - positions.mean(axis=0)) ** 2, axis=1))))}
    if compartment_samples is not None:
        labels = np.asarray(compartment_samples)
        if labels.shape != (len(transforms),):
            raise ContractError("invalid_compartment_samples")
        names = sorted(set(labels.tolist()))
        probabilities = np.asarray([(labels == name).mean() for name in names])
        entropy = -float(np.sum(probabilities[probabilities > 0] * np.log(probabilities[probabilities > 0])))
        result.update({"compartments": names, "compartment_probabilities": probabilities.tolist(),
                       "attribution_entropy_nats": entropy})
    return result


def display_contract(map_artifact, display_pixels):
    """Change display size without changing measured support or inference."""
    if isinstance(display_pixels, bool) or not isinstance(display_pixels, int) or display_pixels < 1:
        raise ContractError("invalid_display_resolution")
    return {
        "display_pixels": display_pixels,
        "effective_resolution_mm": map_artifact.get("effective_resolution_mm"),
        "map_sha256": map_artifact.get("map_sha256"),
        "support_sha256": map_artifact.get("support_sha256"),
        "estimate_sha256": map_artifact.get("estimate_sha256"),
        "interval_sha256": map_artifact.get("interval_sha256"),
        "evidence_inflated": False,
    }
