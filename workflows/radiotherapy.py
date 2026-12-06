"""Research-only RT service orchestration. No device control or clinical plan export.

Services resolve pre-staged immutable asset IDs. They must implement onkorag.rt/v1;
these routes are not claimed to be native APIs of any public model repository.
"""
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import re

from onkorag.integrations.http import post_json, ProviderError
from onkorag.privacy.egress import EgressPolicy


from onkorag.integrations.contracts import digest, fields, text, number, asset


def validate_plan(case):
    fields(case, {"ct", "structures", "frame_id", "machine_id", "beam_model", "prescription",
                  "contour_review_id", "metrics", "comparison_tolerance_gy", "qa_protocol_id"})
    for key in ("ct", "structures", "beam_model"):
        asset(case[key])
    for key in ("frame_id", "machine_id", "contour_review_id", "qa_protocol_id"):
        text(case[key])
    p = case["prescription"]
    fields(p, {"total_dose_gy", "fractions", "target", "prescriber_review_id"})
    number(p["total_dose_gy"], True)
    if type(p["fractions"]) is not int or p["fractions"] < 1:
        raise ValueError("Fractions must be a positive integer")
    text(p["target"])
    text(p["prescriber_review_id"])
    if not isinstance(case["metrics"], list) or not case["metrics"]:
        raise ValueError("Supply reviewed structure dose objectives")
    ids = []
    for metric in case["metrics"]:
        fields(metric, {"id", "structure", "statistic", "relation", "limit_gy"})
        ids.append(text(metric["id"]))
        text(metric["structure"])
        if metric["statistic"] not in {"mean", "max", "D95", "D98", "D2"} or metric["relation"] not in {"le", "ge"}:
            raise ValueError("Unsupported dose objective")
        number(metric["limit_gy"])
    if len(ids) != len(set(ids)):
        raise ValueError("Dose objective IDs must be unique")
    number(case["comparison_tolerance_gy"], True)


class RTClient:
    def __init__(self, cfg, stage, egress):
        if not cfg.enabled:
            raise ValueError(f"Enable radiotherapy.{stage} only after deploying its service")
        for value in (cfg.endpoint, cfg.model, cfg.revision):
            text(value)
        number(cfg.timeout, True)
        egress.check(cfg.endpoint)
        self.cfg, self.stage, self.egress = replace(cfg), stage, egress

    def call(self, inputs):
        request = {"schema_version": "onkorag.rt/v1", "stage": self.stage, "research_only": True,
                   "model": self.cfg.model, "revision": self.cfg.revision, "inputs": inputs}
        request["input_hash"] = digest(request)
        try:
            response = post_json(self.cfg.endpoint, request, self.cfg.token(), self.cfg.timeout, self.egress)
        except ProviderError as exc:
            raise ProviderError(f"RT {self.stage}: {exc}") from None
        expected = {k: request[k] for k in ("schema_version", "stage", "model", "revision", "input_hash")}
        if (not isinstance(response, dict) or any(response.get(k) != v for k, v in expected.items())
                or response.get("status") != "ok" or not isinstance(response.get("result"), dict)):
            raise ProviderError(f"Invalid RT {self.stage} response or provenance")
        return response["result"], expected


class RadiotherapyPipeline:
    def __init__(self, cfg):
        self.cfg = cfg
        self.egress = EgressPolicy(cfg.privacy.egress_allowlist)

    def client(self, stage):
        if stage not in self.cfg.radiotherapy:
            raise ValueError(f"Configure radiotherapy.{stage}")
        return RTClient(self.cfg.radiotherapy[stage], stage, self.egress)

    def plan(self, case, *, voxelwise=False):
        case = deepcopy(case)
        validate_plan(case)
        clients = {s: self.client(s) for s in ("planning", "dose", "verification")}
        # Independent calculations require different declared engines as well as endpoints.
        a, b = clients["dose"].cfg, clients["verification"].cfg
        if a.endpoint == b.endpoint or a.model == b.model:
            raise ValueError("Dose verification requires a separately configured independent engine")
        proposed, provenance = clients["planning"].call(case)
        fields(proposed, {"plan", "prescription_hash", "frame_id", "machine_id", "beam_model_sha256"})
        asset(proposed["plan"])
        if (proposed["prescription_hash"] != digest(case["prescription"])
                or proposed["frame_id"] != case["frame_id"] or proposed["machine_id"] != case["machine_id"]
                or proposed["beam_model_sha256"] != case["beam_model"]["sha256"]):
            raise ProviderError("Planning service changed prescription or geometry/machine context")
        inputs = {**case, "plan": proposed["plan"]}
        if voxelwise:
            inputs["return_voxel_grid"] = True
        results, trace = {}, {"planning": provenance}
        for stage in ("dose", "verification"):
            result, trace[stage] = clients[stage].call(inputs)
            fields(result, {"dose", "plan_sha256", "frame_id", "machine_id", "beam_model_sha256", "units", "metrics_gy"}
                   | ({"grid"} if voxelwise else set()))
            asset(result["dose"])
            if (result["plan_sha256"] != proposed["plan"]["sha256"] or result["frame_id"] != case["frame_id"]
                    or result["machine_id"] != case["machine_id"] or result["beam_model_sha256"] != case["beam_model"]["sha256"]
                    or result["units"] != "Gy"):
                raise ProviderError("Dose result has inconsistent units, geometry or plan/machine identity")
            metrics = result["metrics_gy"]
            if not isinstance(metrics, dict) or set(metrics) != {m["id"] for m in case["metrics"]}:
                raise ProviderError("Dose result is missing required structure metrics")
            for value in metrics.values():
                number(value)
            results[stage] = result
        checks = []
        for metric in case["metrics"]:
            first, second = (results[s]["metrics_gy"][metric["id"]] for s in ("dose", "verification"))
            objectives = all(v <= metric["limit_gy"] if metric["relation"] == "le" else v >= metric["limit_gy"]
                             for v in (first, second))
            checks.append({"id": metric["id"], "objectives_met": objectives,
                           "difference_gy": abs(first - second),
                           "comparison_within_supplied_tolerance": abs(first - second) <= case["comparison_tolerance_gy"]})
        passed = all(c["objectives_met"] and c["comparison_within_supplied_tolerance"] for c in checks)
        return {"status": "research_draft_pending_qa" if passed else "research_draft_flagged",
                "clinical_release": False, "device_control": False, "prescription": case["prescription"],
                "plan": proposed["plan"], "calculations": results, "checks": checks, "provenance": trace,
                "required_review": ["radiation_oncologist", "medical_physicist", "commissioned_TPS_and_patient_specific_QA"],
                "uncertainty": {"dose_coverage_established": False, "machine_calibration_established": False,
                    "note": "Scalar metric agreement is not voxel-level dose validation or clinical approval. Claim conformal coverage does not cover physical dose."}}

    def calibration(self, measurement):
        measurement = deepcopy(measurement)
        fields(measurement, {"machine_id", "beam_model", "measurement_record", "dosimeter_certificate",
                            "protocol_id", "conditions_id", "measured_at", "operator_review_id",
                            "points", "tolerance_percent"})
        for key in ("machine_id", "protocol_id", "conditions_id", "measured_at", "operator_review_id"):
            text(measurement[key])
        for key in ("beam_model", "measurement_record", "dosimeter_certificate"):
            asset(measurement[key])
        number(measurement["tolerance_percent"], True)
        if not isinstance(measurement["points"], list) or not measurement["points"]:
            raise ValueError("Physical measurement points are required")
        comparisons, ids = [], []
        for p in measurement["points"]:
            fields(p, {"id", "measured_gy", "reference_gy", "standard_uncertainty_gy"})
            ids.append(text(p["id"]))
            measured, reference = number(p["measured_gy"], True), number(p["reference_gy"], True)
            number(p["standard_uncertainty_gy"])
            deviation = 100 * (measured - reference) / reference
            comparisons.append({"id": p["id"], "deviation_percent": deviation,
                                "within_supplied_tolerance": abs(deviation) <= measurement["tolerance_percent"]})
        if len(ids) != len(set(ids)):
            raise ValueError("Measurement IDs must be unique")
        analysis, provenance = self.client("calibration").call(measurement)
        fields(analysis, {"machine_id", "measurement_sha256", "anomaly_scores"})
        if analysis["machine_id"] != measurement["machine_id"] or analysis["measurement_sha256"] != measurement["measurement_record"]["sha256"]:
            raise ProviderError("Calibration analysis has mismatched measurement provenance")
        scores = analysis["anomaly_scores"]
        if not isinstance(scores, dict) or set(scores) != set(ids):
            raise ProviderError("Calibration analysis must cover every measured point")
        for score in scores.values():
            if number(score) > 1:
                raise ProviderError("Anomaly score must be between zero and one")
        return {"status": "measurement_analysis_pending_physicist_review", "clinical_release": False,
                "device_control": False, "machine_calibration_established": False,
                "comparisons": comparisons, "model_analysis": analysis, "provenance": provenance,
                "uncertainty": {"measurement_standard_uncertainties_gy": {p["id"]: p["standard_uncertainty_gy"] for p in measurement["points"]},
                    "anomaly_scores_are_calibrated_probabilities": False,
                    "note": "Requires independent physical verification; no correction factors or device commands are generated."}}


def run_radiotherapy(cfg, task, input_path, output_path):
    output_path = Path(output_path)
    if output_path.exists():
        raise ValueError("Refusing to overwrite an existing RT report")
    if task not in {"plan", "calibration", "dose-profile"}:
        raise ValueError("Unknown RT task")
    pipeline = RadiotherapyPipeline(cfg)
    inputs = json.loads(Path(input_path).read_text(encoding="utf-8"))
    if task == "dose-profile":
        from onkorag.workflows.radiotherapy_care import dose_pipeline_id
        result = {"schema_version": "dose-calibration/v1", "pipeline_id": dose_pipeline_id(cfg, inputs["planning"]),
                  "training_donor_ids": [], "records": [], "status": "template_requires_independent_reference_grids"}
    else:
        result = getattr(pipeline, task)(inputs)
    with output_path.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    return result
