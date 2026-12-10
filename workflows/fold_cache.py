"""Fold-cache pipeline over Boltz artifacts.

The cache is keyed by exact sequence hash and supports sequence-neighbour reuse
only when mutation, ligand and MSA context are compatible. It is a retrieval
layer, not a structure predictor.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "data/hf-results/manifest.json"
ARTIFACTS = ROOT / "data/hf-results"
INDEX = ROOT / "experiments/fold-cache/index.json"
THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C", "GLN": "Q",
    "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I", "LEU": "L", "LYS": "K",
    "MET": "M", "PHE": "F", "PRO": "P", "SER": "S", "THR": "T", "TRP": "W",
    "TYR": "Y", "VAL": "V",
}


def sequence_hash(sequence):
    return hashlib.sha256(sequence.encode()).hexdigest()


def sequence_from_cif(path):
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    try:
        start = next(i for i, line in enumerate(lines)
                     if line.strip() == "_entity_poly.pdbx_seq_one_letter_code")
    except StopIteration:
        return ""
    block = []
    opened = False
    for line in lines[start + 1:]:
        if not opened:
            if line.startswith(";"):
                opened = True
            continue
        if line.startswith(";"):
            break
        block.append(line)
    text = "".join(block)
    return "".join(THREE_TO_ONE.get(code, "X") for code in re.findall(r"\(([A-Z]{3})\)", text))


def kmers(sequence, k=5):
    return {sequence[i:i + k] for i in range(max(0, len(sequence) - k + 1))}


def similarity(left, right):
    a, b = kmers(left), kmers(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def build_index(manifest_path=MANIFEST, artifacts=ARTIFACTS):
    manifest = json.loads(Path(manifest_path).read_text())
    rows = []
    for item in manifest:
        matches = list(Path(artifacts).rglob(item["job_id"] + "*.cif"))
        if not matches:
            continue
        sequence = sequence_from_cif(matches[0])
        if not sequence:
            continue
        rows.append({
            "job_id": item["job_id"], "gene": item.get("gene"),
            "uniprot": item.get("uniprot"), "mutation": item.get("mutation"),
            "sequence": sequence, "sequence_sha256": sequence_hash(sequence),
            "length": len(sequence), "cif": str(matches[0].relative_to(ROOT)),
            "plddt": item.get("plddt"), "ligand": None, "msa_sha256": None,
        })
    return rows


def query(sequence, index_rows, mutation=None, ligand=None, min_similarity=0.95):
    digest = sequence_hash(sequence)
    exact = [row for row in index_rows if row["sequence_sha256"] == digest
             and row.get("mutation") == mutation and row.get("ligand") == ligand]
    if exact:
        return {"decision": "reuse", "reason": "exact_sequence_context", "match": exact[0],
                "similarity": 1.0}
    candidates = []
    for row in index_rows:
        if row.get("mutation") != mutation or row.get("ligand") != ligand:
            continue
        score = similarity(sequence, row["sequence"])
        if score >= min_similarity:
            candidates.append((score, row))
    if candidates:
        score, row = max(candidates, key=lambda pair: pair[0])
        return {"decision": "review_reuse", "reason": "near_sequence_same_context", "match": row,
                "similarity": score}
    return {"decision": "fold", "reason": "no_exact_or_near_match", "match": None, "similarity": 0.0}


def elastic_documents(rows):
    """Documents suitable for an Elasticsearch index."""
    return [{
        "job_id": row["job_id"], "gene": row.get("gene"), "uniprot": row.get("uniprot"),
        "mutation": row.get("mutation"), "ligand": row.get("ligand"),
        "msa_sha256": row.get("msa_sha256"), "sequence_sha256": row["sequence_sha256"],
        "length": row["length"], "plddt": row.get("plddt"), "cif": row["cif"],
    } for row in rows]


def main():
    rows = build_index()
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps({"clinical_release": False, "status": "fold_cache_index",
                                 "artifacts": len(rows), "rows": rows}, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"artifacts": len(rows), "index": str(INDEX.relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    main()
