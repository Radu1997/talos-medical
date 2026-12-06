"""Run matched Boltz and CellGemma experiments and publish immutable teacher inputs."""
import argparse
from datetime import datetime
import hashlib
from importlib.metadata import version
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

from onkorag.research.atomic_io import write_json
from onkorag.research.inference_gate import acquire_slot
from onkorag.workflows import cellgemma_replay
from onkorag.workflows.bridge_store import Store, json_digest, read_json, verify_files
from onkorag.workflows.cellgemma_reference import SNAPSHOT_SHA


ROOT = Path(__file__).resolve().parents[3]
FEATURES = ["affinity_pred_value", "affinity_probability_binary", "mean_log_expression_change",
            "rms_log_expression_change"]


def _eligibility(job, specimen, cohort, protocol):
    from onkorag.workflows.longitudinal_augmentation import development
    for k in ("study", "patient", "sample", "arm", "target_ref", "assay_ref", "intervention_ref",
              "condition_ref", "linkage_ref", "drug", "smiles"):
        if not isinstance(job[k], str) or not job[k].strip() or "\n" in job[k] or "\r" in job[k]:
            raise ValueError(f"Missing or malformed pairing field: {k}")
    if job["schema"] != "trajectory-pair.v1" or job["study"] != cohort["study"]:
        raise ValueError("Unexpected job schema or study")
    rows, _ = development(cohort, protocol["folds"], protocol["seed"])
    if (job["patient"], job["arm"]) not in {(r["patient"], r["arm"]) for r in rows}:
        raise ValueError("Pair outside development population or assigned arm")
    if (any(job[k] != specimen[k] for k in ("study", "patient", "sample", "assay_ref", "intervention_ref"))
            or specimen.get("kind") == "cell_line_control" or specimen.get("evidence_class") != "measured"
            or specimen.get("scale") != "tahoe_log_normalized_expression"):
        raise ValueError("Baseline specimen identity or expression scale differs")
    stamps = [datetime.fromisoformat(job[k]) for k in
              ("collected_at", "result_available_at", "cutoff", "first_treatment_at")]
    if any(t.utcoffset() is None for t in stamps) or not stamps[0] <= stamps[1] <= stamps[2] <= stamps[3] or stamps[0] >= stamps[3]:
        raise ValueError("Require baseline assay available by cutoff and collected before treatment")
    concentration = job["concentration_uM"]
    if type(concentration) not in (int, float) or not math.isfinite(concentration) or concentration <= 0:
        raise ValueError("Expected a positive documented experimental concentration")
    condition = f"Drug name: {job['drug']}\nDrug SMILES: {job['smiles']}\nConcentration: {concentration:g} uM"
    if specimen["condition"] != condition:
        raise ValueError("CellGemma intervention differs from proposed paired experiment")


def features(affinity, response, identity):
    if (response["schema"] != "cellgemma.specimen-response.v1" or response["clinical_release"] is not False
            or response["evidence_class"] != "predicted" or response["release"] != cellgemma_replay.RELEASE
            or response["snapshot_sha256"] != SNAPSHOT_SHA or response["stop_reason"] != "eos"
            or response["token_limit_reached"] is not False or response["recognized_signed_tokens"] < 1
            or any(response[k] != identity[k] for k in ("study", "patient", "sample", "condition",
                                                        "assay_ref", "intervention_ref"))):
        raise ValueError("Incomplete, unpinned or unmatched CellGemma response")
    delta = np.asarray(response["log_expression_change"], dtype=float)
    if (delta.shape != (19720,) or len(response["genes"]) != len(delta)
            or len(set(response["genes"])) != len(delta) or not np.isfinite(delta).all()):
        raise ValueError("Invalid Tahoe response axis")
    values = [float(affinity[k]) for k in FEATURES[:2]]
    values.extend([float(delta.mean()), float(np.sqrt(np.mean(delta**2)))])
    if not all(map(math.isfinite, values)) or not 0 <= values[1] <= 1:
        raise ValueError("Invalid molecular teacher outputs")
    return values


def simulate(job_path, state, snapshot, checkpoint, affinity_checkpoint, device, protocol_path):
    from onkorag.workflows.longitudinal_augmentation import load_cohort
    job = read_json(job_path)
    specimen_path = job_path.parent / job["specimen_file"]
    input_path = job_path.parent / job["boltz_input"]
    store = Store(state)
    protocol = read_json(protocol_path)
    study = job["study_key"]
    source = ROOT / protocol["studies"][study]["file"]
    if store.digest(source) != protocol["studies"][study]["sha256"]:
        raise ValueError("Trial source changed")
    specimen = read_json(specimen_path)
    _eligibility(job, specimen, load_cohort(study, source), protocol)
    # Accept only self-contained protein/ligand inputs. No MSA or specimen leaves the host.
    inp = read_json(input_path)
    protein, ligand = (s[k] for s, k in zip(inp["sequences"], ("protein", "ligand")))
    if (len(inp["sequences"]) != 2 or not protein["sequence"] or protein.get("msa") != "empty"
            or hashlib.sha256(protein["sequence"].encode("ascii")).hexdigest() != job["target_sequence_sha256"]
            or inp["properties"] != [{"affinity": {"binder": ligand["id"]}}]
            or ligand["smiles"] != job["smiles"] or set(inp) != {"version", "sequences", "properties"}
            or set(protein) != {"id", "sequence", "msa"} or set(ligand) != {"id", "smiles"}):
        raise ValueError("Expected a self-contained same-ligand Boltz affinity experiment")
    if not list(snapshot.glob("*.safetensors")):
        raise ValueError("Full local CellGemma snapshot required")
    executable = shutil.which("boltz", path=str(Path(sys.executable).parent))
    if not executable:
        raise ValueError("Install Boltz in the active model worker environment")
    identity = {"job": job, "specimen_sha256": store.digest(specimen_path), "input_sha256": store.digest(input_path),
                "source_sha256": store.digest(source), "snapshot_sha256": SNAPSHOT_SHA, "device": device,
                "boltz_checkpoint": store.digest(checkpoint), "affinity_checkpoint": store.digest(affinity_checkpoint),
                "versions": {p: version(p) for p in ("boltz", "torch", "transformers", "numpy")},
                "implementation": [store.digest(Path(__file__)), store.digest(Path(cellgemma_replay.__file__))]}
    def produce(folder):
        write_json(folder / "input.yaml", inp)
        subprocess.run([executable, "predict", str(folder / "input.yaml"), "--out_dir", str(folder),
                        "--accelerator", "gpu" if device == "cuda" else "cpu", "--devices", "1", "--no_kernels",
                        "--checkpoint", str(checkpoint.resolve()), "--affinity_checkpoint",
                        str(affinity_checkpoint.resolve())], check=True)
        outputs = list(folder.rglob("affinity_input.json"))
        if len(outputs) != 1:
            raise ValueError("Missing or ambiguous Boltz affinity result")
        cellgemma_replay.replay(snapshot, folder / "response.json", device=device, specimen=specimen)
        response = read_json(folder / "response.json")
        match = {**job, "condition": specimen["condition"]}
        if response["token_limit_reached"] or response["stop_reason"] != "eos":
            return {"status": "incomplete_generation", "clinical_release": False}
        if response["genes"] != specimen["genes"]:
            raise ValueError("Predicted expression gene order differs from input assay")
        return {"status": "paired", "clinical_release": False, "feature_names": FEATURES,
                "features": features(read_json(outputs[0]), response, match), "study": job["study"],
                "patient": job["patient"], "arm": job["arm"], "sample": job["sample"]}
    with acquire_slot(store.root / "locks" / "paired", slots=1):
        artifact = store.stage("paired", identity, produce)
    return {"status": artifact.result["status"], "receipt": str(artifact.directory / "receipt.json")}


def load_pairs(state, study, source_digest):
    store = Store(state)
    pairs, incomplete = {}, []
    for path in sorted((store.root / "stages" / "paired").glob("*/receipt.json")):
        receipt = read_json(path)
        inputs = receipt["inputs"]
        if inputs["job"]["study_key"] != study:
            continue
        if (inputs["source_sha256"] != source_digest or receipt["key"] != path.parent.name
                or path.parent.name != json_digest({"stage": "paired", "inputs": inputs})
                or "result.json" not in receipt["files"]):
            raise ValueError("Changed source or invalid paired simulation receipt")
        verify_files(path.parent, receipt["files"], store.digest)
        pair = read_json(path.parent / "result.json")
        if pair["status"] == "incomplete_generation":
            incomplete.append(receipt["key"])
            continue
        patient = pair["patient"]
        if (pair["status"] != "paired" or pair["clinical_release"] is not False or pair["feature_names"] != FEATURES
                or any(pair[k] != inputs["job"][k] for k in ("patient", "study", "sample", "arm"))
                or len(pair["features"]) != len(FEATURES) or not all(map(math.isfinite, pair["features"]))
                or patient in pairs):
            raise ValueError("Invalid or ambiguous paired experiment")
        pairs[patient] = {**pair, "receipt_key": receipt["key"]}
    return pairs, incomplete


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("job", type=Path)
    p.add_argument("--state", type=Path, default=ROOT / "experiments/longitudinal-augmentation")
    p.add_argument("--protocol", type=Path, default=ROOT / "config/longitudinal-augmentation.json")
    for name in ("snapshot", "checkpoint", "affinity-checkpoint"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = p.parse_args(argv)
    print(json.dumps(simulate(args.job, args.state, args.snapshot, args.checkpoint,
                              args.affinity_checkpoint, args.device, args.protocol), indent=2))


if __name__ == "__main__":
    main()
