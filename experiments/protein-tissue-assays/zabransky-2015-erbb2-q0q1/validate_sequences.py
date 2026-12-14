from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / "sources"
DERIVED = ROOT / "derived"
DERIVED.mkdir(exist_ok=True)


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def read_fasta(name: str) -> tuple[str, dict]:
    raw = (SOURCES / name).read_bytes()
    text = raw.decode("ascii")
    header = next(line for line in text.splitlines() if line.startswith(">"))
    sequence = "".join(line.strip() for line in text.splitlines() if not line.startswith(">")).upper()
    assert re.fullmatch(r"[A-Z]+", sequence)
    return sequence, {
        "file": f"sources/{name}",
        "header": header,
        "raw_sha256": sha256_bytes(raw),
        "raw_bytes": len(raw),
        "normalized_sequence_sha256": sha256_bytes(sequence.encode("ascii")),
        "sequence_length": len(sequence),
    }


def transcript_record(accession: str, protein: str) -> dict:
    sequence, fasta = read_fasta(f"{accession}.fasta")
    gb = (SOURCES / f"{accession}.gb").read_text(encoding="ascii")
    match = re.search(r"^     CDS             (\d+)\.\.(\d+)$", gb, re.MULTILINE)
    assert match, accession
    cds_start, cds_end = map(int, match.groups())
    translation_match = re.search(r'/translation="([A-Z\s]+)"', gb)
    assert translation_match, accession
    translation = "".join(translation_match.group(1).split())
    return {
        "accession_version": accession,
        "fasta": fasta,
        "cds_start_1_based": cds_start,
        "cds_end_1_based": cds_end,
        "cds_length": cds_end - cds_start + 1,
        "genbank_translation_matches_np_004439_2": translation == protein,
        "residues_1_based": {str(position): protein[position - 1] for position in (427, 767, 777, 1248)},
        "codons": {
            str(position): {
                "coding_dna": sequence[cds_start - 1 + 3 * (position - 1): cds_start - 1 + 3 * position],
                "transcript_coordinates_1_based": [cds_start + 3 * (position - 1), cds_start + 3 * position - 1],
            }
            for position in (427, 767, 777)
        },
        "paper_v777l_c_2329g_t": {
            "reference_base": sequence[cds_start - 1 + 2329 - 1],
            "alternate_base": "T",
            "reference_matches_g": sequence[cds_start - 1 + 2329 - 1] == "G",
            "transcript_coordinate_1_based": cds_start + 2329 - 1,
        },
    }


protein, protein_fasta = read_fasta("NP_004439.2.fasta")
record_3 = transcript_record("NM_004448.3", protein)
record_4 = transcript_record("NM_004448.4", protein)
seq_3 = "".join(line.strip() for line in (SOURCES / "NM_004448.3.fasta").read_text().splitlines() if not line.startswith(">"))
seq_4 = "".join(line.strip() for line in (SOURCES / "NM_004448.4.fasta").read_text().splitlines() if not line.startswith(">"))
cds_3 = seq_3[record_3["cds_start_1_based"] - 1:record_3["cds_end_1_based"]]
cds_4 = seq_4[record_4["cds_start_1_based"] - 1:record_4["cds_end_1_based"]]


def substituted(changes: dict[int, str]) -> str:
    residues = list(protein)
    for position, residue in changes.items():
        residues[position - 1] = residue
    return "".join(residues)


candidates = {}
for job_id, changes, expected_hash in (
    ("0bab4e98f16890d9d7e56494", {427: "K"}, "2ff7f7cd287950e4eb1dc6b791e24cf51e446774dfa26dc94aa1e727d9b1b73c"),
    ("36d5340d6c4e2c12896d9bf7", {777: "L"}, "c89a2c1ddbc5d0434c1135e6267164e48dff68415a355e71f82204c9ff15dfab"),
    ("8aaacc2b03e5d8d7520d3e06", {767: "M"}, "b0f6e0fb0a4f09de4d3a76410e13d1d5139fe7498197272f6d432c11eb5be8cc"),
):
    sequence = substituted(changes)
    observed_hash = sha256_bytes(sequence.encode("ascii"))
    candidates[job_id] = {
        "substitutions_relative_to_np_004439_2": [f"p.{protein[position - 1]}{position}{residue}" for position, residue in changes.items()],
        "derived_normalized_sequence_sha256": observed_hash,
        "structure_audit_sequence_sha256": expected_hash,
        "exact_hash_match": observed_hash == expected_hash,
    }

result = {
    "schema_version": "talos.q0q1.sequence-validation.v1",
    "reference": {
        "protein_accession_version": "NP_004439.2",
        "fasta": protein_fasta,
        "residues_1_based": {str(position): protein[position - 1] for position in (427, 767, 777, 1248)},
        "matches_first_cached_comparison_sequence_sha256": protein_fasta["normalized_sequence_sha256"] == "2ff7f7cd287950e4eb1dc6b791e24cf51e446774dfa26dc94aa1e727d9b1b73c",
    },
    "transcripts": [record_3, record_4],
    "coding_sequences_identical_between_nm_004448_3_and_4": cds_3 == cds_4,
    "full_transcript_sequences_identical_between_nm_004448_3_and_4": seq_3 == seq_4,
    "candidate_structure_reconstruction": candidates,
    "first_cached_sequence_reconciliation": {
        "reference_protein_residue_427": "N",
        "first_cached_residue_427": "K",
        "first_cached_difference_from_np_004439_2": "p.N427K",
        "v777l_candidate_difference_from_np_004439_2": "p.V777L only by exact normalized-sequence hash",
        "i767m_candidate_difference_from_np_004439_2": "p.I767M only by exact normalized-sequence hash",
        "k427_provenance_in_first_cached_sequence": "unknown",
        "biological_interpretation_of_k427n": "not_established; N427 is the NP_004439.2 reference residue",
    },
    "scope": "read-only sequence mapping; no folding, fitting, training, or patient genotype assignment",
}
assert len(protein) == 1255
assert protein[426] == "N" and protein[776] == "V" and protein[1247] == "Y"
assert record_3["paper_v777l_c_2329g_t"]["reference_matches_g"]
assert record_4["paper_v777l_c_2329g_t"]["reference_matches_g"]
assert all(item["exact_hash_match"] for item in candidates.values())
path = DERIVED / "sequence-validation.json"
path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
