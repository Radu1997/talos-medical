"""Reconcile renderer, treatment and research artifacts for an inbox of cohort requests."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import math
from pathlib import Path
import sys
import time
import uuid

from onkorag.research.atomic_io import write_json
from onkorag.research.inference_gate import acquire_slot
from onkorag.workflows.bridge_store import Backoff, Store, json_digest, read_json, verify_files
from onkorag.workflows.renderer_bridge import describe_renderer
from onkorag.workflows.treatment_bridge import assess_treatment
from onkorag.workflows.research_bridge import publish_research


PACKAGE = Path(__file__).resolve().parents[1]
SOURCES = {
    "renderer": ["workflows/renderer_bridge.py", "core/artifacts.py"],
    "treatment": ["workflows/treatment_bridge.py", "integrations/ddi.py", "integrations/toxicity.py",
                  "core/numbers.py"],
    "research": ["workflows/research_bridge.py", "workflows/experiment_queue.py", "rag/corpus.py", "rag/retriever.py",
                 "research/elastic_bulk.py", "core/artifacts.py"],
    "reconstruct": ["research/tumor_reconstruction.py", "research/reconstruction_evidence.py",
                    "research/tissue_calibration.py", "development/tissue_sim_3d.py",
                    "imaging/breast_tissue_properties.py", "imaging/fold_features.py",
                    "integrations/alphagenome_annotation.py", "integrations/snv_contract.py"],
}


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def resolve(base, value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("An input path must be a nonempty string")
    return (base / value).resolve()


def report_path(path):
    return path / "report.json" if path.is_dir() else path


def manifest_signature(path, digest, listing):
    """Bind the pointer and the actual bytes, including files behind its checksum manifest."""
    manifest = read_json(path)
    files = manifest if listing is None else manifest[listing]
    verify_files(path.parent, files, digest)
    return [str(path), digest(path)]


def previous_case(path, state_root):
    if not path.exists():
        return {}
    try:
        value = read_json(path)
        if not isinstance(value, dict) or not {"status", "request"} <= value.keys():
            raise ValueError("Invalid case state")
        return value
    except (ValueError, UnicodeError):
        quarantine = state_root / "quarantine"
        quarantine.mkdir(exist_ok=True)
        path.rename(quarantine / f"case-{path.stem}-{uuid.uuid4().hex}.json")
        return {}


class Harness:
    def __init__(self, state):
        self.store = Store(state)
        self.code = {}
        for stage, names in SOURCES.items():
            paths = [*names, "workflows/bridge_store.py", "workflows/cohort_bridge.py",
                     "research/atomic_io.py", "core/artifacts.py"]
            self.code[stage] = json_digest({name: self.store.digest(PACKAGE/name) for name in paths})
        self.runtime = {pkg: version(pkg) for pkg in ("numpy", "scipy", "scikit-learn")}
        self.runtime["python"] = sys.version.split()[0]

    def stage(self, name, inputs, produce):
        identity = {"code": self.code[name], "runtime": self.runtime, **inputs}
        return self.store.stage(name, identity, produce)

    def build(self, base, recipe):
        """Materialize an offline reconstruction when a request supplies crawler source data."""
        from onkorag.research.tissue_calibration import calibrate
        from onkorag.research.tumor_reconstruction import run

        if not isinstance(recipe, dict) or set(recipe) - {"source", "gene", "folds", "slides", "size",
                                                          "steps", "volumes", "seed"}:
            raise ValueError("Invalid reconstruction recipe")
        source = resolve(base, recipe["source"])
        gene = recipe["gene"]
        if not isinstance(gene, str) or not gene:
            raise ValueError("Missing target gene")
        if not isinstance(recipe.get("folds", []), list):
            raise ValueError("folds must be a list of file paths")
        folds = [resolve(base, f) for f in recipe.get("folds", [])]
        slides = resolve(base, recipe["slides"]) if recipe.get("slides") else None
        receipt = source / "modality-fetch.json"
        counts = read_json(receipt)["modality"]
        inputs = [receipt, source/"samples.json", source/"study.json", *folds]
        for assay in ("mutation", "cna", "mrna", "methylation", "protein"):
            if assay in counts:
                inputs.append(source / ("mutations.jsonl" if assay == "mutation" else assay + ".jsonl"))
        if slides:
            inputs.append(slides)
        params = {name: recipe.get(name, default) for name, default in
                  (("size", 24), ("steps", 12), ("seed", 7), ("volumes", 3))}
        if (any(type(value) is not int for value in params.values()) or params["size"] < 8
                or params["steps"] < 1 or params["volumes"] < 0):
            raise ValueError("Reconstruction expects integer parameters, size >= 8, steps >= 1 and volumes >= 0")

        def hashes():
            return {str(p): self.store.digest(p) for p in inputs}
        before = hashes()

        def generate(stage):
            # Keep source models inside the durable stage so a missing NPZ also invalidates its cache.
            models = stage / "models"
            molecular = run(source, models, gene, folds=folds, **params)
            tissue = calibrate(molecular, slides, volumes=params["volumes"]) if slides else None
            if hashes() != before:
                raise OSError("Crawler inputs changed during reconstruction")
            return {"molecular": str((molecular/"report.json").relative_to(stage)),
                    "tissue": str(tissue.relative_to(stage)) if tissue else None}

        artifact = self.stage("reconstruct", {"sources": before, "gene": gene, "params": params,
                                               "fold_order": list(map(str, folds))}, generate)
        return (artifact.directory / artifact.result["molecular"],
                artifact.directory / artifact.result["tissue"] if artifact.result["tissue"] else None)

    def process(self, job):
        base = job.parent
        spec = read_json(job)
        if (not isinstance(spec, dict) or spec.get("schema") != "cohort-bridge.v1" or
                set(spec) - {"schema", "session", "reconstruct", "renderer_run", "tissue_report",
                             "study_dir", "source_metadata", "treatment_evidence", "treatment_catalog"}):
            raise ValueError("Invalid cohort-bridge.v1 request")
        if sum(k in spec for k in ("session", "renderer_run", "reconstruct")) != 1:
            raise ValueError("Choose one of session, renderer_run or reconstruct")
        if "tissue_report" in spec and "renderer_run" not in spec:
            raise ValueError("tissue_report accompanies an explicit renderer_run")
        study = None
        pending_study = False
        if "session" in spec:
            pointer = resolve(base, spec["session"])
            session = read_json(pointer)
            variant = session.get("variant_mapping", {})
            if variant.get("status") != "completed":
                raise FileNotFoundError(f"Waiting for completed variant_mapping receipt in {pointer}")
            molecular = resolve(pointer.parent, variant["molecular_report"])
            tissue = resolve(pointer.parent, variant["tissue_report"]) if variant.get("tissue_report") else None
            upstream = session.get("research", {})
            if upstream.get("status") == "completed":
                study = resolve(pointer.parent, upstream["report"]).parent
            else:
                pending_study = True
        elif "reconstruct" in spec:
            molecular, tissue = self.build(base, spec["reconstruct"])
        else:
            molecular = resolve(base, spec["renderer_run"])
            tissue = resolve(base, spec["tissue_report"]) if spec.get("tissue_report") else None
        if "study_dir" in spec:
            study = resolve(base, spec["study_dir"])
            pending_study = False
        molecular = report_path(molecular)
        tissue = report_path(tissue) if tissue else None
        metadata = resolve(base, spec["source_metadata"]) if spec.get("source_metadata") else None

        def renderer_inputs():
            values = {k: manifest_signature(p, self.store.digest, "files") for k,p in
                      (("molecular", molecular), ("tissue", tissue)) if p is not None}
            if metadata:
                values["source_metadata"] = [str(metadata), self.store.digest(metadata)]
            return values
        r_inputs = renderer_inputs()

        def verify_geometry(_):
            result = describe_renderer(molecular, tissue, source_metadata=metadata)
            if renderer_inputs() != r_inputs:
                raise OSError("Renderer inputs changed during verification")
            return result
        renderer = self.stage("renderer", r_inputs, verify_geometry)

        evidence_file = resolve(base, spec["treatment_evidence"]) if "treatment_evidence" in spec else None
        catalog = resolve(base, spec["treatment_catalog"]) if spec.get("treatment_catalog") else None
        def current_evidence():
            return collect_evidence(renderer.result, evidence_file, catalog)
        evidence = current_evidence()
        treatment = self.stage("treatment", {"renderer":renderer.key, "evidence":json_digest(evidence)},
                               lambda _: assess_treatment(renderer.result, evidence))

        def study_input():
            return manifest_signature(study/"checksums.json", self.store.digest, None) if study else None
        study_sig = study_input()
        def publish(output):
            result = publish_research(renderer.result, treatment.result, study, output)
            if study_input() != study_sig:
                raise OSError("Study export changed during publication")
            return result
        research = self.stage("research", {"renderer":renderer.key, "treatment":treatment.key, "study":study_sig},
                              publish)
        if (r_inputs != renderer_inputs() or study_sig != study_input() or
                json_digest(evidence) != json_digest(current_evidence()) or read_json(job) != spec or
                ("session" in spec and read_json(pointer) != session)):
            raise OSError("Published input changed during reconciliation; retry with the next snapshot")

        stages = {name: str(artifact.directory) for name, artifact in
                  (("renderer", renderer), ("treatment", treatment), ("research", research))}
        status = "complete" if treatment.result["status"] == "linked" else "awaiting_evidence"
        return {"status": "waiting_input" if pending_study else status, "pending_study": pending_study,
                "stages": stages, "treatment_status": treatment.result["status"],
                "evidence_inbox": str(evidence_file) if evidence_file else None,
                "evidence_catalog": str(catalog) if catalog else None,
                "requests": str(research.directory/research.result["evidence_requests"]),
                "hypotheses": str(research.directory/research.result["hypotheses"]),
                "experiment_queue": str(research.directory/research.result["experiment_queue"]),
                "missing": treatment.result["missing_inputs"]}

    def cycle(self, inbox):
        if not inbox.is_dir():
            raise FileNotFoundError(f"Request inbox does not exist: {inbox}")
        summaries = {}
        # A dead process releases its OS lock. Separate workers can safely share a state directory.
        with acquire_slot(self.store.root/"owner", slots=1):
            binding = self.store.root/"inbox.json"
            if binding.exists() and read_json(binding) != str(inbox.resolve()):
                raise ValueError("This state directory belongs to another request inbox")
            if not binding.exists():
                write_json(binding, str(inbox.resolve()))
            jobs = sorted(inbox.glob("*.json"))
            active = {job.stem for job in jobs}
            for state in (self.store.root/"cases").glob("*.json"):
                if state.stem not in active:
                    old = previous_case(state, self.store.root)
                    if old and old["status"] != "retired":
                        write_json(state, {"status": "retired", "request": old["request"], "updated": timestamp(),
                                           "previous_publication": old.get("stages", old.get("previous_publication", {}))})
            for path in jobs:
                state = self.store.root/"cases"/(path.stem + ".json")
                try:
                    value = self.process(path)
                except FileNotFoundError as exc:
                    value = {"status": "waiting_input", "reason": str(exc)}
                except Backoff as exc:
                    value = {"status": "retry_scheduled", "reason": str(exc)}
                except Exception as exc:
                    value = {"status": "failed", "reason": f"{type(exc).__name__}: {exc}"}
                value["request"] = str(path.resolve())
                old = previous_case(state, self.store.root)
                if "stages" in old and "stages" not in value:
                    value["previous_publication"] = old["stages"]
                elif "previous_publication" in old and "stages" not in value:
                    value["previous_publication"] = old["previous_publication"]
                comparable = {k:v for k,v in old.items() if k != "updated"}
                if comparable != value:
                    write_json(state, {**value, "updated":timestamp()})
                    print(f"{path.stem}: {value['status']} ({state})", flush=True)
                summaries[path.stem] = value["status"]
        return summaries


def collect_evidence(renderer, evidence_file=None, catalog=None):
    """Route independently deposited records to the matching immutable geometry."""
    volumes = {(v["study"], v["patient"], v["sample"], v["sha256"]) for v in renderer["volumes"]}
    selected = {}

    def ingest(path, shared):
        manifest = read_json(path)
        if (not isinstance(manifest, dict) or type(manifest.get("schema_version")) is not int
                or manifest["schema_version"] != 1 or not isinstance(manifest.get("records"), list)):
            raise ValueError(f"Invalid treatment deposit: {path}")
        for record in manifest["records"]:
            scope = tuple(record[k] for k in ("study", "patient", "sample", "volume_sha256"))
            if shared and scope not in volumes:
                continue
            rid = record["record_id"]
            if not isinstance(rid, str) or not rid:
                raise ValueError(f"Invalid treatment record ID in {path}")
            if rid in selected and selected[rid] != record:
                raise ValueError(f"Conflicting treatment records for {rid}")
            selected[rid] = record

    if evidence_file and evidence_file.exists():
        ingest(evidence_file, False)
    if catalog and catalog.exists():
        if not catalog.is_dir():
            raise ValueError(f"Expected treatment catalog directory: {catalog}")
        for deposit in sorted(catalog.glob("*.json")):
            ingest(deposit, True)
    return {"schema_version": 1, "records": [selected[k] for k in sorted(selected)]} if selected else None


def main(argv=None, *, harness_factory=Harness, inbox_default="config/workflow-inbox",
         state_default="artifacts/three-module-harness", description=__doc__):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("command", choices=("run", "watch", "status", "requests", "experiments", "stop"))
    parser.add_argument("--inbox", type=Path, default=Path(inbox_default))
    parser.add_argument("--state", type=Path, default=Path(state_default))
    parser.add_argument("--interval", type=float, default=30)
    parser.add_argument("--cycles", type=int, help="Limit watch cycles for supervised jobs and testing")
    args = parser.parse_args(argv)
    if not math.isfinite(args.interval) or args.interval <= 0 or (args.cycles is not None and args.cycles < 1):
        parser.error("Use a positive interval and cycle count")
    state = args.state.resolve()
    stop_file = state/"stop.json"
    if args.command in ("status", "requests", "experiments"):
        cases = {p.stem: read_json(p) for p in sorted((state/"cases").glob("*.json"))}
        if args.command != "status":
            field = "requests" if args.command == "requests" else "experiment_queue"
            cases = {name: read_json(Path(case[field])) for name, case in cases.items() if field in case}
        print(json.dumps(cases, indent=2))
        return 0
    if args.command == "stop":
        write_json(stop_file, {"at": timestamp()})
        return 0
    harness = harness_factory(state)
    if args.command == "run":
        statuses = harness.cycle(args.inbox.resolve())
        print(json.dumps(statuses, sort_keys=True))
        return int(any(s in ("failed", "retry_scheduled", "waiting_input") for s in statuses.values()))

    # A new explicit watch command supersedes prior stop requests.
    stop_at_start = read_json(stop_file) if stop_file.exists() else None
    print(f"Watching {args.inbox.resolve()} every {args.interval:g}s using {state}", flush=True)
    count = 0
    while True:
        harness.cycle(args.inbox.resolve())
        count += 1
        if args.cycles and count >= args.cycles:
            return 0
        deadline = time.monotonic() + args.interval
        while time.monotonic() < deadline:
            if stop_file.exists() and read_json(stop_file) != stop_at_start:
                return 0
            time.sleep(min(0.5, max(0, deadline - time.monotonic())))


if __name__ == "__main__":
    raise SystemExit(main())
