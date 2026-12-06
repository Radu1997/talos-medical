"""Patient-level simultaneous whole-grid split-conformal dose intervals.

References must come from an independently validated measurement/physics workflow.
Intervals bound reference-grid error under exchangeability; they do not establish
optimality, deliverability, physical truth or absence of hallucination.
"""
from copy import deepcopy
import json
import math
from pathlib import Path

import numpy as np

from onkorag.conformal.split import conformal_quantile


def grid_array(grid):
    required = {"shape", "spacing_mm", "origin_mm", "direction", "frame_id", "units", "values"}
    if not isinstance(grid, dict) or set(grid) != required or grid["units"] != "Gy":
        raise ValueError("Dose grid requires explicit geometry and Gy units")
    shape = grid["shape"]
    if (not isinstance(shape, list) or len(shape) != 3 or any(type(x) is not int or x < 1 for x in shape)
            or math.prod(shape) > 1_000_000):
        raise ValueError("Dose grid must be 3D with at most one million voxels")
    if not isinstance(grid["frame_id"], str) or not grid["frame_id"]:
        raise ValueError("Dose grid requires frame identity")
    try:
        spacing, origin, direction = (np.asarray(grid[k], float) for k in ("spacing_mm", "origin_mm", "direction"))
        values = np.asarray(grid["values"], float)
    except (ValueError, TypeError):
        raise ValueError("Invalid numeric dose grid") from None
    if (spacing.shape != (3,) or origin.shape != (3,) or direction.shape != (3, 3)
            or not all(np.isfinite(x).all() for x in (spacing, origin, direction, values))
            or (spacing <= 0).any() or not np.allclose(direction.T @ direction, np.eye(3), atol=1e-6)
            or values.shape != (math.prod(shape),) or (values < 0).any()):
        raise ValueError("Invalid geometry, shape or nonfinite/negative dose")
    return values


def paired_error(predicted, reference):
    a, b = grid_array(predicted), grid_array(reference)
    if any(predicted[k] != reference[k] for k in predicted if k != "values"):
        raise ValueError("Dose grids must have identical geometry; no implicit resampling")
    return float(np.max(np.abs(a - b)))


class DoseConformal:
    def __init__(self, alpha=.1):
        if not 0 < alpha < 1:
            raise ValueError("Dose alpha must be between zero and one")
        self.alpha, self.q, self.donors, self.pipeline_id = alpha, math.inf, set(), None
        self.training = set()

    @classmethod
    def load(cls, path, pipeline_id, alpha=.1):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("schema_version") != "dose-calibration/v1" or data.get("pipeline_id") != pipeline_id:
            raise ValueError("Dose calibration belongs to a different pipeline")
        obj, scores = cls(alpha), []
        records = data.get("records")
        if not isinstance(records, list) or not records:
            raise ValueError("Independent dose calibration records are required")
        training = set(data.get("training_donor_ids", []))
        for row in records:
            donor = row.get("donor_id")
            if not isinstance(donor, str) or not donor or donor in obj.donors or donor in training:
                raise ValueError("Dose calibration donors must be unique and disjoint from training")
            if (row.get("reference_kind") not in {"independent_physics", "measurement"}
                    or not isinstance(row.get("review_id"), str) or not row["review_id"].strip()):
                raise ValueError("Independent reviewed reference dose is required")
            scores.append(paired_error(row["prediction"], row["reference"]))
            obj.donors.add(donor)
        obj.q, obj.pipeline_id = conformal_quantile(np.array(scores), alpha), pipeline_id
        obj.training = training
        return obj

    def interval(self, grid, donor_id):
        values = grid_array(grid)
        if donor_id in self.donors or donor_id in self.training:
            raise ValueError("Inference donor overlaps training or dose calibration")
        finite = math.isfinite(self.q)
        return {"method": "patient_max_absolute_voxel_error_split_conformal",
                "status": "reference_calibrated" if finite else "insufficient_calibration",
                "alpha": self.alpha, "target_simultaneous_coverage": 1 - self.alpha,
                "n_calibration_patients": len(self.donors), "radius_gy": self.q if finite else None,
                "geometry": {k: deepcopy(v) for k, v in grid.items() if k != "values"},
                "lower_gy": np.maximum(0, values - self.q).tolist() if finite else None,
                "upper_gy": (values + self.q).tolist() if finite else None,
                "physical_correctness_established": False, "optimality_established": False,
                "assumptions": ["Independent reference accuracy and patient-level exchangeability.",
                    "Frozen segmentation, optimizer, dose model, QA protocol and voxel selection.",
                    "Simultaneous reference-grid coverage is marginal over new patients, not a patient-specific certainty."]}
