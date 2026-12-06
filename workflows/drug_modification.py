"""Reconcile structure edits, CellGemma expression scenarios and measured in-vitro injury."""
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import subprocess
import sys

from rdkit import Chem

from onkorag.integrations.drug_modifications import OPERATIONS, enumerate_modifications
from onkorag.research.atomic_io import write_json
from onkorag.workflows import analogue_timeline as timeline
from onkorag.workflows import cellgemma_replay, cohort_bridge
from onkorag.workflows.bridge_store import Store, json_digest, read_json


ROOT = Path(__file__).resolve().parents[3]
SCREEN = ROOT / "scripts/screen_toxicity.py"


def canonical(smiles):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None or mol.GetNumAtoms() == 0 or len(Chem.GetMolFrags(mol)) != 1:
        raise ValueError("Expected one resolved parent or analogue structure")
    return Chem.MolToSmiles(mol, isomericSmiles=True)


def proposals(spec):
    parent = canonical(spec["parent"]["smiles"])
    limit = spec["limit_per_edit"]
    if type(limit) is not int or limit < 1:
        raise ValueError("limit_per_edit must be a positive integer")
    operations = set(spec["operations"])
    if not operations or operations.difference(OPERATIONS):
        raise ValueError("Unrecognized analogue operation")
    records = [{"operation": "parent", "smiles": parent}]
    records.extend(r for r in enumerate_modifications(parent, limit) if r["operation"] in operations)
    for r in records:
        r["id"] = Chem.MolToInchiKey(Chem.MolFromSmiles(r["smiles"]))
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("Candidate structures have duplicate molecular identifiers")
    return records


def runtime(packages):
    result = {}
    for name in packages:
        try:
            result[name] = version(name)
        except PackageNotFoundError:
            result[name] = None
    return result


class ModificationHarness(cohort_bridge.Harness):
    def __init__(self, state):
        self.store = Store(state)

    def hashes(self, files):
        return {str(p): self.store.digest(p) for p in sorted(files)}

    def process(self, job):
        spec = read_json(job)
        if spec["schema"] != "drug-modification.v1":
            raise ValueError("Expected drug-modification.v1")
        protocol = spec["protocol"]
        timeline.validate_protocol(protocol)
        candidates = proposals(spec)
        parent = candidates[0]["id"]
        protocol_id = json_digest(protocol)
        deposit = cohort_bridge.resolve(job.parent, spec["evidence_dir"])
        snapshot = cohort_bridge.resolve(job.parent, spec["snapshot"])
        def deposits():
            return self.hashes([*deposit.glob("baseline.json"), *(deposit/"observations").glob("*.json")])
        initial = deposits()
        baseline_path = deposit / "baseline.json"
        baseline = read_json(baseline_path) if baseline_path.is_file() else None
        if baseline is not None and (baseline["tumor_system"] != protocol["tumor_system"] or
                                     baseline.get("kind") != "cell_line_control" or not baseline["control_id"] or
                                     not baseline["study"] or baseline.get("evidence_class") != "measured" or
                                     baseline["protocol_id"] != protocol_id or not baseline["assay_ref"]):
            raise ValueError("Baseline assay must match the study protocol and tumor system")
        observed = {}
        ids = {c["id"]: c["smiles"] for c in candidates}
        for path in sorted((deposit / "observations").glob("*.json")):
            r = read_json(path)
            cid = r["candidate_id"]
            if (r["schema"] != "analogue-assay.v1" or r["evidence_class"] != "measured"
                    or cid in observed or r["protocol_id"] != protocol_id or canonical(r["smiles"]) != ids.get(cid)
                    or not r["assay_ref"] or any(r[k] != protocol[k] for k in
                                                ("tumor_system", "normal_system", "assay", "bath"))):
                raise ValueError(f"Unmatched or duplicate assay record in {path.name}")
            observed[cid] = r
        def snapshot_hashes():
            return self.hashes(p for p in snapshot.rglob("*") if p.is_file())
        weights = snapshot_hashes()
        model_present = any(snapshot.glob("*.safetensors"))
        common = self.hashes([Path(__file__), Path(timeline.__file__),
                              ROOT/"src/onkorag/integrations/drug_modifications.py"])
        screening_files = [SCREEN, *(ROOT/"frontend"/n for n in ("toxicity.py","toxicity_metrics.py","toxicity_evidence.py")),
                           *(ROOT/"data/toxicity/models").glob("*.json")]
        screen_identity = {"inputs": self.hashes(screening_files), "runtime": runtime(["numpy", "rdkit"])}
        model_identity = {"snapshot": weights, "runner": self.store.digest(Path(cellgemma_replay.__file__)),
                          "runtime": runtime(["torch", "transformers", "safetensors", "numpy"]),
                          "seed": spec["seed"], "device": spec["device"]}
        rows, requests = [], []
        if not model_present:
            requests.append({"need":"cellgemma_snapshot", "path": str(snapshot)})
        if baseline is None:
            requests.append({"need":"measured_tumor_baseline", "path": str(baseline_path)})
        concentrations = sorted({s["uM"] for s in protocol["bath"] if s["uM"] > 0})
        for compound in candidates:
            cid, smiles = compound["id"], compound["smiles"]
            def screen(out):
                subprocess.run([sys.executable, str(SCREEN), "--offline", "--smiles", smiles,
                                "--out", str(out/"screen.json")], check=True, stdout=subprocess.DEVNULL)
                return {"candidate_id":cid, "report":"screen.json"}
            artifact = self.store.stage("screen", {**screen_identity, "smiles":smiles}, screen)
            screening = artifact.directory / "screen.json"
            descriptors = read_json(screening)["endpoints"]
            responses, receipts = {}, []
            if baseline is not None and model_present:
                for concentration in concentrations:
                    name = spec["parent"]["name"] if cid == parent else spec["parent"]["name"] + " analogue"
                    condition = f"Drug name: {name}\nDrug SMILES: {smiles}\nConcentration: {concentration:g} uM"
                    specimen = {**baseline, "condition":condition, "intervention_ref":f"{protocol_id}/{cid}"}
                    def infer(out):
                        receipt = out/"expression.json"
                        cellgemma_replay.replay(snapshot, receipt, spec["seed"], spec["device"], specimen=specimen)
                        return {"receipt":receipt.name}
                    run = self.store.stage("expression", {**model_identity, "condition":condition,
                        "baseline":initial[str(baseline_path)], "protocol_id":protocol_id}, infer)
                    record = run.directory/"expression.json"
                    receipt = read_json(record)
                    receipts.append({"uM":concentration, "receipt":str(record),
                                     "complete":not receipt["token_limit_reached"]})
                    if not receipt["token_limit_reached"]:
                        responses[concentration] = timeline.signature(receipt, protocol["signature"])
                    else:
                        requests.append({"need":"complete_expression_generation", "candidate_id":cid, "uM":concentration})
            evidence = observed.get(cid, {})
            series, metrics = timeline.simulate(protocol, responses, evidence)
            for endpoint in ("tumor_viable_fraction", "normal_injury_fraction"):
                present = {point["h"] for point in evidence.get(endpoint, [])}
                missing = sorted(set(protocol["assessment_hours"]) - present)
                if missing:
                    requests.append({"need":endpoint, "candidate_id":cid, "missing_hours":missing,
                                     "path":str(deposit/"observations"/(cid+".json"))})
            rows.append({**compound, "metrics":metrics, "timeline":series, "expression_receipts":receipts,
                         "screen":str(screening), "structural_hazards":{k:{"status":v["status"],
                             "prediction_set":v["prediction_set"]} for k,v in descriptors.items()},
                         "assay_evidence":evidence or None})
        ranking = timeline.rank(rows, parent)
        def publish(out):
            write_json(out/"candidates.json", rows)
            write_json(out/"requests.json", {"protocol_id":protocol_id,"requests":requests})
            write_json(out/"protocol.json", protocol)
            handoff = {"schema":"drug-modification-handoff.v1", "protocol_id":protocol_id,
                       "protocol":protocol, "parent_id":parent, "candidates":candidates, "ranking":ranking,
                       "requests":[{k:v for k,v in request.items() if k != "path"} for request in requests]}
            write_json(out/"handoff.json", handoff)
            return {"protocol_id":protocol_id, "parent_id":parent, "candidate_count":len(rows),
                    "analogue_count":len(rows)-1, "ranking":ranking, "outstanding_requests":len(requests)}
        if deposits() != initial or snapshot_hashes() != weights or read_json(job) != spec or self.hashes(screening_files) != screen_identity["inputs"]:
            raise OSError("Inputs changed during candidate evaluation")
        release = self.store.stage("comparison", {"code":common, "request":spec, "evidence":initial,
                                   "candidates":json_digest(rows), "requests":json_digest(requests)}, publish)
        return {"status":"awaiting_evidence" if requests else "published", "ranking_status":ranking["status"],
                "release":str(release.directory/"result.json"), "candidates":str(release.directory/"candidates.json"),
                "handoff":str(release.directory/"handoff.json"),
                "requests":str(release.directory/"requests.json"), "stages":{"comparison":str(release.directory)}}


def main(argv=None):
    return cohort_bridge.main(argv, harness_factory=ModificationHarness, inbox_default="config/drug-modification-inbox",
                              state_default="artifacts/drug-modification", description=__doc__)


if __name__ == "__main__":
    raise SystemExit(main())
