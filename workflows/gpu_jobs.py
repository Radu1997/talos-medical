"""On-demand GPU jobs for folding and CellGemma.

Every job also gets a watchdog that destroys its GPU instance when the worker
exits, so a finished (or crashed) job cannot leave a running instance behind.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
JOBS = ROOT / "experiments/talos-gpu-jobs"
CONFIG = ROOT / "config" / "local.toml"
SCRIPTS = {"fold": ROOT / "scripts/run_gpu_fold_job.py",
           "cellgemma": ROOT / "scripts/run_gpu_cellgemma_job.py",
           "cellgemma_set": ROOT / "scripts/run_gpu_cellgemma_set_job.py"}
TARGETS = {"MTOR", "ESR1", "ERBB2", "BRCA1", "PARP1", "TUBB", "TUBB1"}
# Fallback owner tags used by the two workers when a per-job tag is not available.
OWNER_TAGS = {"fold": {"onkorag-boltz-ephemeral"},
              "cellgemma": {"onkorag-cellgemma-candidates"},
              "cellgemma_set": {"onkorag-cellgemma-candidates"}}


def _path(job_id):
    return JOBS / (job_id + ".json")


def _write(job_id, payload):
    JOBS.mkdir(parents=True, exist_ok=True)
    _path(job_id).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def _read(job_id):
    return json.loads(_path(job_id).read_text())


def cleanup(kind, tag=None):
    """Destroy every GPU instance this job could own. Returns the ids deleted."""
    from onkorag.integrations.vultr_boltz_lifecycle import VultrAPI, load_config
    cfg = load_config(CONFIG)
    api = VultrAPI(cfg["api_key"])
    wanted = set(OWNER_TAGS.get(kind, set()))
    if tag:
        wanted.add(tag)
    deleted = []
    errors = []
    for instance in api.list_instances():
        tags = set(instance.get("tags") or [])
        if not (tags & wanted):
            continue
        try:
            api.delete_instance(instance["id"])
            deleted.append(instance["id"])
        except Exception as exc:  # noqa: BLE001 - keep going, report what failed
            errors.append({"id": instance["id"], "error": type(exc).__name__ + ": " + str(exc)[:200]})
    return {"deleted": deleted, "errors": errors}


def _watchdog(process, job_id, kind, tag):
    process.wait()
    try:
        report = cleanup(kind, tag)
        payload = _read(job_id)
        payload["gpu_cleanup"] = {"status": "destroyed" if not report["errors"] else "incomplete",
                                  **report}
        _write(job_id, payload)
    except Exception as exc:  # noqa: BLE001 - cleanup must not mask job result
        try:
            payload = _read(job_id)
            payload["gpu_cleanup"] = {"status": "failed", "error": type(exc).__name__ + ": " + str(exc)[:500]}
            _write(job_id, payload)
        except Exception:  # noqa: BLE001
            pass


def start(kind, target):
    if kind not in SCRIPTS:
        raise ValueError("Unsupported GPU job kind")
    target = str(target or "").upper()
    if target not in TARGETS:
        raise ValueError("Unsupported target")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    job_id = f"{kind}-{target}-{stamp}"
    tag = "onkorag-gpu-" + job_id
    payload = {"clinical_release": False, "job_id": job_id, "kind": kind,
               "target": target, "status": "queued", "created_at": stamp, "gpu_tag": tag}
    _write(job_id, payload)
    environment = dict(os.environ, PYTHONPATH=str(ROOT / "src"), ONKORAG_GPU_TAG=tag)
    process = subprocess.Popen([sys.executable, "-B", str(SCRIPTS[kind]), "--job", str(_path(job_id))],
                               cwd=str(ROOT), env=environment,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               start_new_session=True)
    threading.Thread(target=_watchdog, args=(process, job_id, kind, tag), daemon=True).start()
    return payload


def status(job_id):
    path = _path(str(job_id))
    if not path.is_file():
        raise ValueError("GPU job not found")
    return json.loads(path.read_text())
