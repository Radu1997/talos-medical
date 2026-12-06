"""Map cBioPortal specimen variants to reference and mutant structures and available RNA response inputs."""
import json
from pathlib import Path
import re
import numpy as np

from onkorag.core.artifacts import file_sha256
from onkorag.research.atomic_io import write_json
from onkorag.research.reconstruction_evidence import canonical_fold
from onkorag.workflows.cellgemma_replay import replay


AMINO = dict(zip("ALA ARG ASN ASP CYS GLU GLN GLY HIS ILE LEU LYS MET PHE PRO SER THR TRP TYR VAL".split(),
                 "ARNDCEQGHILKMFPSTWYV"))


def map_structures(report_file, fold_file, metadata, pdb, condition_dir, snapshot, output):
    report = json.loads(report_file.read_bytes())
    info = json.loads(metadata.read_bytes())[0]
    study = report["run"]["study"]
    if (info["gene"] != report["run"]["gene"] or info["uniprotAccession"] != "P42336"
            or info["taxId"] != 9606 or Path(info["pdbUrl"]).name != pdb.name):
        raise ValueError("AlphaFold reference identity differs from the molecular input")
    residues = {}
    for line in pdb.read_text().splitlines():
        if line.startswith("ATOM  ") and line[12:16].strip() == "CA" and line[21] == info["chainId"]:
            pos = int(line[22:26])
            aa = AMINO[line[17:20]]
            if aa != info["uniprotSequence"][pos - 1]:
                raise ValueError("Reference coordinates and UniProt sequence disagree")
            residues[pos] = aa, np.array([float(line[k:k+8]) for k in (30, 38, 46)]), float(line[60:66])
    if not residues:
        raise ValueError("Missing canonical chain")
    coords = np.array([r[1] for r in residues.values()])
    fold = canonical_fold(fold_file)
    if report["run"]["canonical_folds"].get(fold["change"]) != fold:
        raise ValueError("Boltz input differs from reconstruction receipt")
    for name in ("variants.json", "predictions.jsonl"):
        if file_sha256(report_file.parent / name) != report["files"][name]:
            raise ValueError("Unverified molecular input " + name)
    mutations = json.loads((report_file.parent / "variants.json").read_bytes())
    rows = [json.loads(s) for s in (report_file.parent / "predictions.jsonl").read_text().splitlines()]
    participants = {r["sample"]:r["patient"] for r in rows}
    evidence, responses, incomplete = [], [], []
    for sample, patient in sorted(participants.items()):
        mapped = []
        for variant in mutations.get(sample, []):
            change = variant.get("proteinChange") or ""
            m = re.fullmatch(r"([A-Z])(\d+)([A-Z])", change)
            entry = {"variant": change, "alphafold": None, "boltz": None}
            if m:
                site = residues.get(int(m[2]))
                if site and site[0] == m[1]:
                    neighbors = int(np.sum(np.linalg.norm(coords-site[1], axis=1) <= 8)) - 1
                    entry["alphafold"] = {"reference": info["entryId"], "plddt": site[2], "neighbors_8A": neighbors}
                    if change == fold["change"]:
                        entry["boltz"] = fold
            mapped.append(entry)
        evidence.append({"study": study, "sample": sample, "patient": patient, "structures": mapped})
    for path in sorted(condition_dir.glob("*.json")):
        record = json.loads(path.read_bytes())
        if record["study"] != study or participants.get(record["sample"]) != record["patient"]:
            raise ValueError("CellGemma specimen does not match the cohort")
        filename = "response-" + file_sha256(path) + ".json"
        if snapshot.is_dir():
            replay(snapshot, output / filename, device=record.get("device", "cpu"), specimen=record)
            receipt = json.loads((output / filename).read_bytes())
            if receipt["stop_reason"] == "eos" and receipt["token_limit_reached"] is False:
                responses.append(filename)
            else:
                incomplete.append({"receipt": filename, "reason": receipt["stop_reason"]})
    write_json(output / "specimen-structures.json", evidence)
    disease = {"brca":"breast"}.get(report["run"]["cancer_type"], report["run"]["cancer_type"])
    return {"study":study, "disease":disease, "specimens":len(evidence), "alphafold_specimens":sum(any(v["alphafold"] for v in r["structures"]) for r in evidence),
            "boltz_specimens":sum(any(v["boltz"] for v in r["structures"]) for r in evidence),
            "cellgemma_responses":responses, "cellgemma_incomplete":incomplete,
            "cellgemma_conditions":len(list(condition_dir.glob("*.json"))),
            "cellgemma_local_snapshot":snapshot.is_dir(), "reference":info["pdbUrl"],
            "scope":"Canonical reference and single-variant structural features; specimen-specific RNA perturbation only with compatible evidence"}
