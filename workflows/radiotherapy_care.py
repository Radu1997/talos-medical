"""ST-triggered research segmentation, planning and whole-grid uncertainty."""
from copy import deepcopy
import json
from pathlib import Path

from onkorag.workflows.radiotherapy import RadiotherapyPipeline
from onkorag.integrations.contracts import digest, asset, text
from onkorag.conformal.dose import DoseConformal, grid_array, paired_error
from onkorag.integrations.http import ProviderError
from onkorag.privacy.egress import EgressBlocked


def dose_pipeline_id(cfg, planning):
    """Scope calibration to fixed implementation, service revisions and physics protocol."""
    source = Path(__file__).parents[1]
    return digest({"schema": "rt-care/v1", "services": {
        key: {"endpoint": cfg.radiotherapy[key].endpoint, "model": cfg.radiotherapy[key].model,
              "revision": cfg.radiotherapy[key].revision}
        for key in ("segmentation", "planning", "dose", "verification")},
        "beam_model": planning["beam_model"], "machine_id": planning["machine_id"],
        "qa_protocol_id": planning["qa_protocol_id"],
        "implementation": {p: digest((source / p).read_text(encoding="utf-8"))
                           for p in ("workflows/radiotherapy.py", "workflows/radiotherapy_care.py",
                                     "integrations/contracts.py", "conformal/dose.py")}})


class RTCare:
    def __init__(self, cfg, offline=False):
        self.cfg, self.offline, self.cache = cfg, offline, {}

    def apply(self, plan, patient_id):
        if plan.status != "draft" or not any("ST" in o.therapy.split("+") for o in plan.options):
            return {"status": "not_indicated", "clinical_release": False}
        if self.offline:
            return {"status": "offline_skipped", "clinical_release": False}
        if not self.cfg.rt_care.inputs_file:
            return {"status": "blocked_missing_rt_inputs", "clinical_release": False}
        try:
            inputs = json.loads(Path(self.cfg.rt_care.inputs_file).read_text(encoding="utf-8"))
            if not isinstance(inputs, dict):
                raise ValueError("RT manifest must map Patient IDs to RT inputs")
            if patient_id not in inputs:
                return {"status": "blocked_missing_patient_rt_inputs", "clinical_release": False}
            row = inputs[patient_id]
            key = digest({"row": row, "services": {k: (v.model, v.revision, v.endpoint, v.enabled)
                          for k, v in self.cfg.radiotherapy.items()}, "alpha": self.cfg.rt_care.alpha_dose,
                          "calibration": Path(self.cfg.rt_care.dose_calibration_file).read_text(encoding="utf-8")
                          if self.cfg.rt_care.dose_calibration_file else None})
            if key not in self.cache:
                self.cache[key] = self.run(row)
            return deepcopy(self.cache[key])
        except (ValueError, TypeError, KeyError, OSError, ProviderError, EgressBlocked):
            # Never copy endpoint bodies, file contents, tokens or identifiers into a clinical note.
            return {"status": "blocked_rt_validation_or_service_error", "clinical_release": False,
                    "message": "RT inputs, endpoint results or dose calibration failed validation; inspect the configured research inputs/services."}

    def run(self, row):
        planning = deepcopy(row["planning"])
        text(row["donor_id"])
        pipe = RadiotherapyPipeline(self.cfg)
        # Check all dependencies before contacting a paid segmentation service.
        for stage in ("segmentation", "planning", "dose", "verification"):
            pipe.client(stage)
        pipeline_id = dose_pipeline_id(self.cfg, planning)
        calibrated = DoseConformal.load(self.cfg.rt_care.dose_calibration_file, pipeline_id,
                                       self.cfg.rt_care.alpha_dose) if self.cfg.rt_care.dose_calibration_file else None
        if calibrated and (row["donor_id"] in calibrated.donors or row["donor_id"] in calibrated.training):
            raise ValueError("Inference donor overlaps dose calibration/training")
        segmentation, seg_trace = pipe.client("segmentation").call({
            "ct": planning["ct"], "frame_id": planning["frame_id"],
            "structures": sorted({m["structure"] for m in planning["metrics"]} | {planning["prescription"]["target"]})})
        if set(segmentation) != {"structures", "frame_id", "ct_sha256", "labels"}:
            raise ProviderError("Invalid segmentation response")
        asset(segmentation["structures"])
        expected = {m["structure"] for m in planning["metrics"]} | {planning["prescription"]["target"]}
        if (segmentation["ct_sha256"] != planning["ct"]["sha256"]
                or segmentation["frame_id"] != planning["frame_id"]
                or not isinstance(segmentation["labels"], list) or set(segmentation["labels"]) != expected):
            raise ProviderError("Segmentation geometry, CT identity or structures mismatch")
        approval = row.get("contour_approval", {})
        reviewed = (approval.get("sha256") == segmentation["structures"]["sha256"]
                    and isinstance(approval.get("review_id"), str) and bool(approval["review_id"].strip()))
        planning["structures"] = segmentation["structures"]
        # Explicit pending marker is NOT a clinician attestation; all downstream
        # calls are research-only and the report separately exposes review status.
        planning["contour_review_id"] = approval["review_id"] if reviewed else "PENDING_RESEARCH_CONTOUR_REVIEW"
        result = pipe.plan(planning, voxelwise=True)
        predicted = result["calculations"]["dose"]["grid"]
        reference = result["calculations"]["verification"]["grid"]
        for grid in (predicted, reference):
            grid_array(grid)
            if grid["frame_id"] != planning["frame_id"] or any(grid[k] != v for k, v in row["geometry"].items()):
                raise ValueError("Dose grid disagrees with supplied CT geometry")
        if set(row["geometry"]) != set(predicted) - {"values"}:
            raise ValueError("Supply complete expected CT-grid geometry")
        discrepancy = paired_error(predicted, reference)
        dose_cp = calibrated.interval(predicted, row["donor_id"]) if calibrated else {
            "status": "uncalibrated", "physical_correctness_established": False, "optimality_established": False}
        result.update(segmentation=segmentation, segmentation_reviewed=reviewed, pipeline_id=pipeline_id)
        result["provenance"]["segmentation"] = seg_trace
        result["uncertainty"]["dose_conformal"] = dose_cp
        result["uncertainty"]["maximum_engine_discrepancy_gy"] = discrepancy
        radius = dose_cp.get("radius_gy")
        result["uncertainty"]["verification_grid_inside_interval"] = discrepancy <= radius if radius is not None else None
        if result["status"] == "research_draft_flagged" or discrepancy > planning["comparison_tolerance_gy"]:
            result["status"] = "research_draft_flagged"
        elif dose_cp["status"] != "reference_calibrated":
            result["status"] = "research_draft_dose_uncertainty_unavailable"
        elif discrepancy > radius:
            result["status"] = "research_draft_flagged"
        result["optimality_established"] = False
        return result
