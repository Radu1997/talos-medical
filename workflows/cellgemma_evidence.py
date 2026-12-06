"""CellGemma snapshot preflight, condition inventory and feature specification."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from onkorag.core.artifacts import file_sha256
from onkorag.research.atomic_io import write_json
from onkorag.workflows.bridge_store import read_json

REPOSITORY = "google/cellgemma-e4b"
REVISION = "6212145e0131d3744171739ea5232afc6aaa7c76"
LICENSE = "Apache-2.0"
ROOT_FILES = ("README.md", "controls_sample.json", "config.json",
              "tokenizer_config.json", "model.safetensors.index.json")
DECODER_FILES = ("decoders/tahoe/config.json", "decoders/tahoe/model.safetensors",
                 "decoders/tahoe/mean_delta_global.json")


def _digest(path):
    return file_sha256(path) if path.is_file() else None


def manifest(snapshot):
    snapshot = Path(snapshot)
    files = {}
    missing = []
    names = list(ROOT_FILES) + list(DECODER_FILES)
    index = snapshot / "model.safetensors.index.json"
    if index.is_file():
        weight_map = read_json(index).get("weight_map", {})
        names.extend(sorted(set(weight_map.values())))
    for name in names:
        path = snapshot / name
        if not path.is_file():
            missing.append(name)
            continue
        files[name] = {"sha256": _digest(path), "bytes": path.stat().st_size}
    payload = {
        "schema_version": 1, "clinical_release": False,
        "repository": REPOSITORY, "revision": REVISION, "license": LICENSE,
        "snapshot": str(snapshot), "complete": not missing,
        "files": files, "missing": missing,
        "bytes": sum(record["bytes"] for record in files.values()),
    }
    return payload


def preflight(snapshot):
    snapshot = Path(snapshot)
    payload = manifest(snapshot)
    free = shutil.disk_usage(snapshot.parent if snapshot.parent.exists() else Path(".")).free
    runtime = {}
    for name in ("torch", "transformers", "safetensors"):
        try:
            from importlib.metadata import version
            runtime[name] = version(name)
        except Exception:  # noqa: BLE001
            runtime[name] = None
    if not snapshot.is_dir():
        status = "awaiting_snapshot"
    elif not payload["complete"]:
        status = "incomplete_snapshot"
    elif free < payload["bytes"] * 0.1:
        status = "insufficient_disk"
    elif not runtime.get("torch") or not runtime.get("transformers"):
        status = "awaiting_runtime"
    else:
        status = "ready"
    return {"schema_version": 1, "clinical_release": False, "status": status,
            "snapshot": str(snapshot), "complete": payload["complete"],
            "missing": payload["missing"], "bytes": payload["bytes"], "free_bytes": free,
            "runtime": runtime, "device": "cpu_or_cuda"}


def condition_map(ledger):
    by_split = ledger["funnel"]["by_split"]
    rows = []
    labels = {1: "AC only", 2: "AC plus taxane", 3: "AC plus taxane plus trastuzumab",
              4: "other/unknown"}
    for code, label in labels.items():
        rows.append({
            "trial_code": code, "label": label,
            "cellgemma_condition": None,
            "status": "unsupported" if code != 2 else "unsupported",
            "reason": ("no documented CellGemma condition matching this trial regimen; "
                       "taxane class does not identify a specific agent"
                       if code in (2, 3) else "no documented condition"),
            "training_patients": by_split["training"]["regimen_codes"].get(str(code), 0),
            "held_out_patients": by_split["held_out"]["regimen_codes"].get(str(code), 0),
            "supported_for_trajectory": False,
            "source": "https://www.cancerimagingarchive.net/wp-content/uploads/Public-ISPY-1DCEMRIDataSharingDICOMDictionary.pdf",
            "evidence_needed": ["specific agent identity", "documented exposure and units",
                                "documented duration and treatment phase"],
        })
    reference = {
        "trial_code": None, "label": "Panobinostat 0.5 uM (Tahoe reference)",
        "cellgemma_condition": "Drug name: Panobinostat\n0.5 uM",
        "status": "supported_reference", "reason": "published Tahoe example",
        "training_patients": 0, "held_out_patients": 0, "supported_for_trajectory": False,
        "source": "https://huggingface.co/google/cellgemma-e4b/blob/6212145e0131d3744171739ea5232afc6aaa7c76/README.md",
        "evidence_needed": ["none for the reference condition"],
    }
    return {
        "schema_version": 1, "clinical_release": False,
        "rows": [*rows, reference],
        "supported_trajectory_conditions": [],
        "reference_conditions": ["Panobinostat 0.5 uM (Tahoe)"],
        "training_variance": "zero; all 22 training patients are trial code 2",
        "conclusion": "no I-SPY regimen has a supported CellGemma condition; reference replay remains independent",
    }


def feature_spec(snapshot, preflight_payload):
    axis_hash = None
    axis_size = None
    prior = Path(snapshot) / "decoders/tahoe/mean_delta_global.json"
    if prior.is_file():
        genes = sorted(read_json(prior))
        axis_hash = hashlib.sha256("\n".join(genes).encode()).hexdigest()
        axis_size = len(genes)
    return {
        "schema_version": 1, "clinical_release": False,
        "feature_id": "cellgemma_tahoe_mean_abs_residual",
        "formula": "mean(abs(log_expression_change - mean_shift_delta)) over the fixed decoder axis",
        "units": "log-expression",
        "axis_sha256": axis_hash, "axis_genes": axis_size,
        "status": "awaiting_evidence" if preflight_payload["status"] != "ready"
                  or not condition_map({ "funnel": {"by_split": {"training": {"regimen_codes": {}}, "held_out": {"regimen_codes": {}}}}} )["supported_trajectory_conditions"]
                  else "ready",
        "reason": "snapshot or a supported I-SPY condition is unavailable",
        "evidence_class": "predicted",
        "scope": "Tahoe cell-line perturbation; not a patient measurement",
    }


def build(snapshot, ledger_path, out):
    snapshot = Path(snapshot)
    out = Path(out)
    ledger = read_json(Path(ledger_path))
    snapshot_payload = manifest(snapshot)
    preflight_payload = preflight(snapshot)
    conditions = condition_map(ledger)
    feature = feature_spec(snapshot, preflight_payload)
    feature["status"] = "awaiting_evidence"
    feature["reason"] = ("no supported I-SPY CellGemma condition; all training regimens are "
                         "unsupported or constant" if preflight_payload["status"] == "ready"
                         else "snapshot is not available")
    status = {
        "schema_version": 1, "clinical_release": False,
        "snapshot": preflight_payload["status"],
        "condition_support": "none",
        "feature": feature["status"],
        "reference_replay": "awaiting_snapshot" if preflight_payload["status"] != "ready" else "not_run",
        "specimen_feature": "awaiting_evidence",
        "regimen_feature": "awaiting_evidence",
        "conclusion": "pipeline status only; no I-SPY patient is eligible for a CellGemma feature",
    }
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "snapshot-manifest.json", snapshot_payload)
    write_json(out / "preflight.json", preflight_payload)
    write_json(out / "condition-map.json", conditions)
    write_json(out / "feature-spec.json", feature)
    write_json(out / "status.json", status)
    return status
