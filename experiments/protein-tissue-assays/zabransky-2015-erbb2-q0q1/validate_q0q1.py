"""Read-only validation of the frozen Q0/Q1 package and its M0/M1 dependencies.

The only permitted output is validation-receipt.json beside this script. Every
check is observed and recorded; no scientific qualification is inferred from a
successful software/integrity check. This script does not run the historical
M0/M1 test suite and never modifies source or sealed-artifact files.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import traceback
from datetime import datetime, timezone
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Any, Callable

import pikepdf

PACKAGE = Path(__file__).resolve().parent
WORKSPACE = PACKAGE.parents[2]
M0_DIR = WORKSPACE / "experiments/protein-tissue-bridge/ISPY1_1002/9c8df1cf77732b7ef0796a18"
ST_DIR = WORKSPACE / "experiments/ispy1-spatial-mri/ISPY1_1002"
RECEIPT = PACKAGE / "validation-receipt.json"
EXPECTED_M0_SEAL = "452605909f7e1b2f9dd15ab5deda72d48bb43fab8f04f6b5e74eb4b7757faf38"
EXPECTED_ST_SEAL = "dd167d0cf780630ddb812de7304b20105c669a19592252a77d481331c7f333b8"
EXPECTED_ST_RAW = "75b6d6c524ff483b9353d7fdf3700800571adf66378c807aeae91d9ca7dcb9c8"
EXPECTED_AUDIT_CANONICAL = "3246659e22cc7c0b8bb5391e9d96c5ca23221710b94bd0037b51b707a2052eb3"
EXPECTED_CONFIG = "9c8df1cf77732b7ef0796a18"
EXPECTED_DEPENDENCIES = {
    "mri": "f841957a576f271ffa78043acfe42ec6a4d2d404f9d2fd8ee73719e717d8aff4",
    "mask": "752f3da7f63475c192902f2feb848a569378b49de2287ee2da323f3cfd209a71",
    "scenario": "d3ab61a1613fca3c42fab1de5d64331d99036b191a01a38629fd1e2a11929976",
    "structure_index": "cdf48db8acc3d4a67a08b31ac19f6d9bb4340b0f0fe1acabf2aed8e6f3b03cb6",
    "st_artifact": EXPECTED_ST_SEAL,
}
CODE_FILES = (
    "integrations/protein_function_evidence.py",
    "model/protein_tissue_bridge.py",
    "model/protein_tissue_uncertainty.py",
    "rendering/protein_tissue_view.py",
    "workflows/protein_tissue_bridge.py",
)
FORBIDDEN_Q2Q3_FILES = {
    "phosphorylation-observations.csv",
    "cell-count-observations.csv",
    "activity-assay-receipt.json",
    "cellular-assay-receipt.json",
    "rate-identifiability.json",
    "split-manifest.json",
    "activity-model-receipt.json",
    "cell-rate-receipt.json",
    "assay-domain-receipt.json",
    "held-out-evaluation.json",
    "qualification-decision.json",
    "manifest.json",
}
REQUIRED_CONTEXT_FIELDS = {
    "context_id", "identity_state", "preferred_q1_context", "cell_line", "clone",
    "transcript_accession_version", "protein_accession_version",
    "assayed_full_sequence_sha256", "erbb2_engineering", "background_alterations",
    "expression_and_copy_state", "erbb2_measurements", "partner_context", "culture",
    "replicate_and_linkage", "endpoint_inventory", "unmeasured_fields_explicitly_unknown",
    "source_evidence", "pooling_rule", "clinical_release",
}
EXPECTED_CONTEXT_IDS = {
    "mcf10a-parental-egf0.2", "mcf10a-targeted-wt1-egf0.2",
    "mcf10a-targeted-wt2-egf0.2", "mcf10a-targeted-wt3-egf0.2",
    "mcf10a-v777l-single-ki-egf0.2", "mcf10a-v777l-single-ki-egf0",
    "mcf10a-v777l-single-ki-egf20", "mcf10a-pik3ca-e545k-control-egf0.2",
    "mcf10a-v777l-pik3ca-e545k-dki-egf0.2", "mcf10a-pik3ca-e545k-control-egf0",
    "mcf10a-v777l-pik3ca-e545k-dki-egf0", "mcf10a-wt-overexpression-signaling-egf0.2",
    "mcf10a-wt-overexpression-3d-matrigel", "mcf10a-v777l-overexpression-signaling-egf0.2",
    "mcf10a-v777l-overexpression-3d-matrigel",
    *{
        f"mcf7-{variant}-{serum}"
        for variant in ("parental", "targeted-wt1", "targeted-wt2", "v777l", "corrected", "corrected-v777l")
        for serum in ("serum-starved", "serum-supplemented")
    },
}

checks: list[dict[str, Any]] = []
documents: dict[str, Any] = {}
metrics: dict[str, Any] = {}


def sha_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_sha(value: Any) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return sha_bytes(payload)


def sealed_sha(value: dict[str, Any]) -> str:
    return canonical_sha({key: item for key, item in value.items() if key != "artifact_sha256"})


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition: bool, message: str, observed: Any = None) -> None:
    if not condition:
        suffix = "" if observed is None else f"; observed={observed!r}"
        raise AssertionError(message + suffix)


def relative(path: Path) -> str:
    return path.resolve().relative_to(WORKSPACE.resolve()).as_posix()


def document(name: str) -> Any:
    if name not in documents:
        documents[name] = load_json(PACKAGE / name)
    return documents[name]


def record(group: str, name: str, operation: Callable[[], Any]) -> None:
    try:
        observed = operation()
    except Exception as error:  # A failed check must not hide later independent checks.
        checks.append({
            "group": group, "name": name, "status": "failed",
            "error": {"type": type(error).__name__, "message": str(error),
                      "traceback": traceback.format_exc(limit=4)},
        })
    else:
        entry = {"group": group, "name": name, "status": "passed"}
        if observed is not None and observed is not True:
            entry["observed"] = observed
        checks.append(entry)


def run_group(group: str, operation: Callable[[], None]) -> None:
    before = len(checks)
    try:
        operation()
    except Exception as error:
        checks.append({
            "group": group, "name": "group_completion", "status": "failed",
            "error": {"type": type(error).__name__, "message": str(error),
                      "traceback": traceback.format_exc(limit=4)},
        })
    if len(checks) == before:
        checks.append({"group": group, "name": "group_nonempty", "status": "failed",
                       "error": {"type": "ValidationError", "message": "group emitted no checks"}})


def read_fasta(path: Path) -> tuple[str, dict[str, Any]]:
    raw = path.read_bytes()
    text = raw.decode("ascii")
    header = next(line for line in text.splitlines() if line.startswith(">"))
    sequence = "".join(line.strip() for line in text.splitlines() if not line.startswith(">")).upper()
    require(re.fullmatch(r"[A-Z]+", sequence) is not None, "non-letter FASTA sequence", path.name)
    return sequence, {
        "file": relative(path).split("zabransky-2015-erbb2-q0q1/", 1)[-1],
        "header": header, "raw_sha256": sha_bytes(raw), "raw_bytes": len(raw),
        "normalized_sequence_sha256": sha_bytes(sequence.encode("ascii")),
        "sequence_length": len(sequence),
    }


CODONS = (
    "TTT F TTC F TTA L TTG L TCT S TCC S TCA S TCG S TAT Y TAC Y TAA * TAG * "
    "TGT C TGC C TGA * TGG W CTT L CTC L CTA L CTG L CCT P CCC P CCA P CCG P "
    "CAT H CAC H CAA Q CAG Q CGT R CGC R CGA R CGG R ATT I ATC I ATA I ATG M "
    "ACT T ACC T ACA T ACG T AAT N AAC N AAA K AAG K AGT S AGC S AGA R AGG R "
    "GTT V GTC V GTA V GTG V GCT A GCC A GCA A GCG A GAT D GAC D GAA E GAG E "
    "GGT G GGC G GGA G GGG G"
).split()
GENETIC_CODE = dict(zip(CODONS[::2], CODONS[1::2]))


def translate(cds: str) -> str:
    require(len(cds) % 3 == 0, "CDS is not divisible by three", len(cds))
    return "".join(GENETIC_CODE[cds[index:index + 3]] for index in range(0, len(cds), 3))


def walk(value: Any, path: str = "$"):
    if isinstance(value, dict):
        yield path, value
        for key, item in value.items():
            yield from walk(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from walk(item, f"{path}[{index}]")


def validate_json_parsing() -> None:
    paths = sorted(PACKAGE.rglob("*.json"), key=lambda path: relative(path))
    metrics["json_files_discovered"] = len(paths)
    for path in paths:
        name = relative(path)
        record("json_parsing", name, lambda path=path, name=name: documents.setdefault(name, load_json(path)) and True
               if isinstance(documents.get(name), (dict, list)) else load_json(path))
    # setdefault above returns a dict/list, so use a separate explicit parse check for clarity.
    if documents:
        metrics["json_files_parsed"] = len(documents)


def validate_sources() -> None:
    ledger = document("source-ledger.json")
    entries = ledger["sources"]
    by_id = {entry["source_id"]: entry for entry in entries}
    metrics["source_files_declared"] = len(entries)
    record("source_integrity", "selected_article_identity", lambda: (
        require(ledger["selected_primary_article"] == {
            "doi": "10.1073/pnas.1516853112", "pmid": "26508629", "pmcid": "PMC4653184"
        }, "wrong selected article"),
        require(ledger["source_count"] == 12 == len(entries), "source count mismatch", len(entries)),
        require(len(by_id) == len(entries), "duplicate source_id"),
        {"source_count": len(entries), "unique_source_ids": len(by_id)},
    )[-1])
    total = 0
    verified = 0
    for entry in entries:
        source_id = entry["source_id"]
        def verify_source(entry=entry):
            nonlocal verified
            path = PACKAGE / entry["local_path"]
            require(path.is_file(), "source file missing", entry["local_path"])
            observed = {"bytes": path.stat().st_size, "sha256": sha_file(path)}
            require(observed["bytes"] == entry["bytes"], "source byte count mismatch", observed)
            require(observed["sha256"] == entry["sha256"], "source SHA-256 mismatch", observed)
            verified += 1
            return observed
        record("source_integrity", f"source:{source_id}", verify_source)
        total += entry["bytes"]
    record("source_integrity", "source_bytes_total", lambda: (
        require(total == ledger["source_bytes_total"] == 7235038, "source total mismatch", total),
        require(verified == 12, "not all selected sources verified", verified),
        {"source_files_verified": verified, "source_bytes_total": total},
    )[-1])
    metrics["source_files_verified"] = verified
    metrics["source_bytes_verified"] = total
    for index, failure in enumerate(ledger["retrieval_failures_not_used_as_article_evidence"]):
        record("source_integrity", f"preserved_retrieval_failure:{index}", lambda failure=failure: (
            lambda path: (
                require(path.is_file(), "preserved failure response missing", str(path)),
                require(path.stat().st_size == failure["bytes"], "failure-response size mismatch", path.name),
                require(sha_file(path) == failure["sha256"], "failure-response hash mismatch", path.name),
                {"path": failure["preserved_response"], "bytes": failure["bytes"]},
            )[-1]
        )(PACKAGE / failure["preserved_response"]))
    record("source_integrity", "derived_sequence_evidence_links", lambda: (
        lambda evidence: (
            require(sha_file(PACKAGE / evidence["path"]) == evidence["sha256"], "sequence evidence link stale"),
            require(sha_file(PACKAGE / evidence["transformation_code"]) == evidence["transformation_code_sha256"],
                    "sequence transformation hash stale"),
            evidence,
        )[-1]
    )(ledger["derived_sequence_evidence"]))
    record("source_integrity", "no_supplementary_avi_downloaded", lambda: (
        require(not list(PACKAGE.rglob("*.avi")), "unexpected AVI download"),
        require(len(ledger["excluded_downloads"]) == 2, "AVI exclusion ledger incomplete"),
        {"avi_files_present": 0, "excluded_movie_records": 2},
    )[-1])


def validate_pdfs() -> None:
    ledger = document("source-ledger.json")
    by_id = {entry["source_id"]: entry for entry in ledger["sources"]}
    for source_id, expected_pages in (("zabransky_article_pdf", 10), ("zabransky_supplement", 22)):
        def verify_pdf(source_id=source_id, expected_pages=expected_pages):
            entry = by_id[source_id]
            path = PACKAGE / entry["local_path"]
            require(path.read_bytes().startswith(b"%PDF-"), "PDF magic absent", path.name)
            require(entry["pdf_magic_verified"] is True, "PDF magic not declared")
            with pikepdf.open(path) as pdf:
                pages = len(pdf.pages)
            require(pages == expected_pages, "PDF page count mismatch", pages)
            return {"path": entry["local_path"], "pages": pages, "pikepdf": package_version("pikepdf")}
        record("pdf_integrity", source_id, verify_pdf)
    for name, expected_pages in (("derived/article-text-extract.json", 10),
                                 ("derived/supplement-text-extract.json", 22)):
        def verify_extraction(name=name, expected_pages=expected_pages):
            extraction = document(name)
            require(extraction["status"] == "success", "text extraction failed", name)
            data = extraction["data"]
            require(data["total_pages"] == data["extracted_pages"] == expected_pages,
                    "extraction page totals mismatch", name)
            require([page["page"] for page in data["pages"]] == list(range(1, expected_pages + 1)),
                    "extraction pages are not consecutive", name)
            require(all(page["chars"] == len(page["text"]) for page in data["pages"]),
                    "page character counts mismatch", name)
            require(data["total_chars"] == sum(page["chars"] for page in data["pages"]),
                    "total character count mismatch", name)
            return {"path": name, "pages": expected_pages, "characters": data["total_chars"]}
        record("pdf_integrity", f"text_extraction:{name}", verify_extraction)


def validate_sequences() -> None:
    result = document("derived/sequence-validation.json")
    audit = load_json(M0_DIR / "structure-audit.json")
    protein, protein_fasta = read_fasta(PACKAGE / "sources/NP_004439.2.fasta")
    record("sequence_integrity", "reference_fasta_and_residues", lambda: (
        require(protein_fasta == result["reference"]["fasta"], "reference FASTA receipt mismatch"),
        require(len(protein) == 1255, "reference length mismatch", len(protein)),
        require({str(position): protein[position - 1] for position in (427, 767, 777, 1248)}
                == result["reference"]["residues_1_based"] == {"427": "N", "767": "I", "777": "V", "1248": "Y"},
                "reference residues mismatch"),
        require(protein_fasta["normalized_sequence_sha256"]
                == "a5f256fc653515d110f6dd48ad55b8ea21bf6d45af33b7f5c182c6c31455b636",
                "reference sequence digest mismatch"),
        protein_fasta,
    )[-1])
    observed_transcripts = []
    cds_sequences = []
    for accession in ("NM_004448.3", "NM_004448.4"):
        transcript, fasta = read_fasta(PACKAGE / f"sources/{accession}.fasta")
        gb = (PACKAGE / f"sources/{accession}.gb").read_text(encoding="ascii")
        cds_match = re.search(r"^\s+CDS\s+(\d+)\.\.(\d+)\s*$", gb, re.MULTILINE)
        require(cds_match is not None, "CDS annotation missing", accession)
        start, end = map(int, cds_match.groups())
        cds = transcript[start - 1:end]
        cds_sequences.append(cds)
        protein_translation = translate(cds)
        translation_match = re.search(r'/translation="([A-Z\s]+)"', gb)
        require(translation_match is not None, "GenBank translation missing", accession)
        declared_translation = "".join(translation_match.group(1).split())
        require(protein_translation.startswith("M") and protein_translation.endswith("*"),
                "CDS start/stop mismatch", accession)
        require("*" not in protein_translation[:-1], "internal CDS stop", accession)
        require(protein_translation[:-1] == declared_translation == protein,
                "independent CDS translation differs from reference", accession)
        coordinate = start + 2329 - 1
        codon_start = start + 3 * (777 - 1)
        codon = transcript[codon_start - 1:codon_start + 2]
        alternate = "T" + codon[1:]
        require(codon == "GTG" and translate(alternate) == "L", "V777L codon mapping mismatch", accession)
        observed = {
            "accession_version": accession, "fasta": fasta,
            "cds_start_1_based": start, "cds_end_1_based": end, "cds_length": len(cds),
            "genbank_translation_matches_np_004439_2": True,
            "residues_1_based": {str(position): protein[position - 1] for position in (427, 767, 777, 1248)},
            "codons": {
                str(position): {
                    "coding_dna": transcript[start - 1 + 3 * (position - 1):start - 1 + 3 * position],
                    "transcript_coordinates_1_based": [start + 3 * (position - 1), start + 3 * position - 1],
                } for position in (427, 767, 777)
            },
            "paper_v777l_c_2329g_t": {
                "reference_base": transcript[coordinate - 1], "alternate_base": "T",
                "reference_matches_g": transcript[coordinate - 1] == "G",
                "transcript_coordinate_1_based": coordinate,
            },
        }
        observed_transcripts.append(observed)
    record("sequence_integrity", "independent_transcript_cds_mapping", lambda: (
        require(observed_transcripts == result["transcripts"], "transcript receipt mismatch"),
        require(cds_sequences[0] == cds_sequences[1], "CDS sequences should be identical"),
        require(result["coding_sequences_identical_between_nm_004448_3_and_4"] is True, "CDS flag mismatch"),
        require(observed_transcripts[0]["fasta"]["sequence_length"] == 4664
                and observed_transcripts[1]["fasta"]["sequence_length"] == 4557, "transcript lengths mismatch"),
        require(result["full_transcript_sequences_identical_between_nm_004448_3_and_4"] is False,
                "full transcript flag mismatch"),
        {"transcripts": [{"accession": row["accession_version"], "length": row["fasta"]["sequence_length"],
                          "cds": [row["cds_start_1_based"], row["cds_end_1_based"]],
                          "c.2329_coordinate": row["paper_v777l_c_2329g_t"]["transcript_coordinate_1_based"]}
                         for row in observed_transcripts], "cds_identical": True, "full_transcripts_identical": False},
    )[-1])
    expected_candidates = {
        "0bab4e98f16890d9d7e56494": (427, "K", "2ff7f7cd287950e4eb1dc6b791e24cf51e446774dfa26dc94aa1e727d9b1b73c"),
        "36d5340d6c4e2c12896d9bf7": (777, "L", "c89a2c1ddbc5d0434c1135e6267164e48dff68415a355e71f82204c9ff15dfab"),
        "8aaacc2b03e5d8d7520d3e06": (767, "M", "b0f6e0fb0a4f09de4d3a76410e13d1d5139fe7498197272f6d432c11eb5be8cc"),
    }
    audit_entries = {entry.get("job_id"): entry for entry in audit["entries"]}
    for job_id, (position, residue, expected_hash) in expected_candidates.items():
        def verify_candidate(job_id=job_id, position=position, residue=residue, expected_hash=expected_hash):
            candidate = protein[:position - 1] + residue + protein[position:]
            observed_hash = sha_bytes(candidate.encode("ascii"))
            entry = audit_entries[job_id]
            receipt = result["candidate_structure_reconstruction"][job_id]
            require(observed_hash == expected_hash, "candidate reconstruction hash mismatch", job_id)
            require(receipt["derived_normalized_sequence_sha256"] == receipt["structure_audit_sequence_sha256"]
                    == observed_hash and receipt["exact_hash_match"] is True, "candidate receipt mismatch", job_id)
            require(entry["sequence_sha256"] == entry["entity_sequence_sha256"] == observed_hash,
                    "frozen structure-audit sequence mismatch", job_id)
            require(all(chain["observed_sequence_sha256"] == observed_hash for chain in entry["chains"]),
                    "frozen chain sequence mismatch", job_id)
            require(receipt["substitutions_relative_to_np_004439_2"]
                    == [f"p.{protein[position - 1]}{position}{residue}"], "substitution receipt mismatch", job_id)
            return {"job_id": job_id, "substitution": receipt["substitutions_relative_to_np_004439_2"][0],
                    "sequence_sha256": observed_hash}
        record("sequence_integrity", f"candidate:{job_id}", verify_candidate)
    record("sequence_integrity", "k427_reconciliation_and_unknown_provenance", lambda: (
        require(protein[426] == "N", "reference residue 427 is not N"),
        require(result["first_cached_sequence_reconciliation"]["k427_provenance_in_first_cached_sequence"]
                == "unknown", "K427 provenance was overclaimed"),
        require(document("variant-context-ledger.json")["cached_structure_sequence_reconciliation"]
                ["first_cached_difference_from_reference"]["substitution"] == "p.N427K",
                "first cached substitution mislabeled"),
        require(document("variant-context-ledger.json")["cached_structure_sequence_reconciliation"]["new_fold_performed"]
                is False, "new fold incorrectly recorded"),
        {"reference_427": "N", "first_cached_427": "K", "difference_from_reference": "p.N427K",
         "k427_provenance": "unknown"},
    )[-1])


def validate_ledgers() -> None:
    source = document("source-ledger.json")
    rights = document("rights-receipt.json")
    variant = document("variant-context-ledger.json")
    by_id = {entry["source_id"]: entry for entry in source["sources"]}
    references = []
    for name in ("source-ledger.json", "rights-receipt.json", "variant-context-ledger.json"):
        for path, node in walk(document(name)):
            if "source_id" in node:
                references.append((name, path, node))
    def verify_reference_ids():
        unknown = [(name, path, node["source_id"]) for name, path, node in references
                   if node["source_id"] not in by_id]
        require(not unknown, "unknown evidence source_id", unknown)
        return {"source_id_references_verified": len(references)}
    record("ledger_links", "all_source_ids_resolve", verify_reference_ids)
    def verify_reference_hashes():
        hashed = [(name, path, node) for name, path, node in references if "source_sha256" in node]
        wrong = [(name, path) for name, path, node in hashed
                 if node["source_sha256"] != by_id[node["source_id"]]["sha256"]]
        require(not wrong, "stale evidence source_sha256", wrong)
        return {"source_hash_references_verified": len(hashed)}
    record("ledger_links", "all_evidence_hashes_match", verify_reference_hashes)
    record("ledger_links", "source_snapshot_links", lambda: (
        lambda snapshot: (
            require(snapshot["article_sha256"] == by_id["zabransky_article_pdf"]["sha256"], "article snapshot stale"),
            require(snapshot["supplement_sha256"] == by_id["zabransky_supplement"]["sha256"], "supplement snapshot stale"),
            require(sha_file(PACKAGE / snapshot["sequence_validation"]) == snapshot["sequence_validation_sha256"],
                    "sequence snapshot stale"),
            require((PACKAGE / snapshot["source_ledger"]).is_file() and (PACKAGE / snapshot["rights_receipt"]).is_file(),
                    "snapshot ledger missing"),
            snapshot,
        )[-1]
    )(variant["source_snapshot"]))
    contexts = variant["contexts"]
    context_by_id = {context["context_id"]: context for context in contexts}
    metrics["context_records"] = len(contexts)
    record("ledger_links", "context_identity_required_fields_and_vocabulary", lambda: (
        require(len(contexts) == 27, "context count mismatch", len(contexts)),
        require(len(context_by_id) == len(contexts), "duplicate context_id"),
        require(set(context_by_id) == EXPECTED_CONTEXT_IDS, "unexpected context identity set",
                sorted(set(context_by_id) ^ EXPECTED_CONTEXT_IDS)),
        require(all(REQUIRED_CONTEXT_FIELDS <= set(context) for context in contexts), "context required fields missing"),
        require(set(variant["state_vocabulary"]) == {"exact", "partial", "ambiguous", "mismatched", "unknown"},
                "five-state vocabulary incomplete"),
        require(all(context["identity_state"] in variant["state_vocabulary"] for context in contexts),
                "invalid context identity state"),
        require(all(context["clinical_release"] is False and context["cell_line"]["patient_record_used"] is False
                    for context in contexts), "context clinical/patient flag mismatch"),
        require(all(context["replicate_and_linkage"]["raw_replicate_values_available"] is False
                    for context in contexts), "raw replicate availability overclaimed"),
        {"contexts": len(contexts), "vocabulary": sorted(variant["state_vocabulary"])},
    )[-1])
    preferred = [context for context in contexts if context["preferred_q1_context"]]
    record("ledger_links", "preferred_context_and_separate_controls", lambda: (
        require(len(preferred) == 1, "expected exactly one preferred context", len(preferred)),
        require(preferred[0]["context_id"] == variant["preferred_context"]["context_id"]
                == "mcf10a-v777l-single-ki-egf0.2", "preferred context pointer mismatch"),
        require(preferred[0]["culture"]["assay_medium"]["egf"] == "0.2 ng/mL EGF", "preferred EGF mismatch"),
        require(preferred[0]["erbb2_engineering"]["zygosity"] == "heterozygous_at_targeted_ERBB2_locus",
                "preferred zygosity mismatch"),
        require(preferred[0]["culture"]["culture_dimension"] == "2D", "preferred dimension mismatch"),
        require(all(context_by_id[f"mcf10a-{control}-egf0.2"]["culture"]["assay_medium"]["egf"] == "0.2 ng/mL EGF"
                    for control in ("parental", "targeted-wt1", "targeted-wt2", "targeted-wt3")),
                "separate controls missing"),
        {"preferred_context_id": preferred[0]["context_id"], "preferred_contexts": 1, "separate_controls": 4},
    )[-1])
    record("ledger_links", "condition_and_engineering_separation", lambda: (
        require([context_by_id[f"mcf10a-v777l-single-ki-{condition}"]["culture"]["assay_medium"]["egf"]
                 for condition in ("egf0", "egf0.2", "egf20")]
                == ["0 ng/mL EGF", "0.2 ng/mL EGF", "20 ng/mL EGF"], "EGF conditions pooled or mislabeled"),
        require(context_by_id["mcf10a-v777l-single-ki-egf20"]["endpoint_inventory"]["preferred_pairing"]
                == "not_established_for_20_ng_per_mL_because_no_preferred_untreated_molecular_observation_is_inventoried",
                "20 ng/mL molecular/cellular pairing overclaimed"),
        require("PIK3CA E545K" in context_by_id["mcf10a-pik3ca-e545k-control-egf0.2"]["background_alterations"]["PIK3CA"],
                "PIK3CA-only control background lost"),
        require(all(context["culture"]["culture_dimension"].startswith("3D")
                    for context in contexts if context["context_id"].endswith("3d-matrigel")),
                "3D context not separated"),
        require(all(context["identity_state"] == "mismatched" for context in contexts
                    if "overexpression" in context["context_id"]), "overexpression not marked mismatched"),
        require(all(context["identity_state"] == "ambiguous" for context in contexts
                    if "mcf7-corrected" in context["context_id"]), "MCF7 ambiguity not retained"),
        {"egf_ng_per_ml": [0, 0.2, 20], "overexpression_contexts": 4, "mcf7_contexts": 12},
    )[-1])
    record("ledger_links", "assay_protocol_inventory", lambda: (
        require(variant["molecular_assay_protocol"]["pher2_antibody"]["catalog"] == "06-229", "pHER2 antibody mismatch"),
        require(variant["molecular_assay_protocol"]["total_her2_antibody"]["catalog"] == "2242", "total HER2 antibody mismatch"),
        require(variant["molecular_assay_protocol"]["loading_control"]["catalog"] == "5174", "GAPDH antibody mismatch"),
        require(variant["molecular_assay_protocol"]["lysate_harvest"].startswith("48 h"), "lysate harvest mismatch"),
        require(variant["cellular_assay_protocol"]["starting_count"] == 20000, "cell starting count mismatch"),
        require(variant["cellular_assay_protocol"]["plate_format"] == "six-well tissue-culture dishes", "plate format mismatch"),
        require(variant["cellular_assay_protocol"]["counter"] == "Beckman Coulter counter", "cell counter mismatch"),
        require(variant["cellular_assay_protocol"]["raw_counts"] == "unknown", "raw counts overclaimed"),
        require(variant["molecular_assay_protocol"]["raw_band_intensities"] == "unknown", "raw intensities overclaimed"),
        {"molecular_protocol": "pHER2 Tyr1248/total HER2", "cellular_protocol": "20,000 cells/six-well/Beckman Coulter"},
    )[-1])
    discrepancies = {row["discrepancy_id"]: row for row in variant["source_discrepancies"]}
    record("ledger_links", "three_source_discrepancies_unresolved", lambda: (
        require(set(discrepancies) == {"drug-assay-egf-units", "dki-gene-label", "mcf7-corrected-allele-description"},
                "discrepancy inventory mismatch"),
        require(all(row["state"] == "ambiguous" for row in discrepancies.values()), "discrepancy silently resolved"),
        require(discrepancies["drug-assay-egf-units"]["main_methods"] == "20 ng/uL EGF in the main drug-inhibitor methods",
                "main drug-assay units changed"),
        require(discrepancies["drug-assay-egf-units"]["supplement_and_drug_figures"] == "20 ng/mL EGF",
                "supplement drug-assay units changed"),
        require("not the preferred untreated 0.2 ng/mL" in discrepancies["drug-assay-egf-units"]["scope"],
                "drug discrepancy scope lost"),
        require("HER2 E545K" in discrepancies["dki-gene-label"]["table_s1_wording"]
                and discrepancies["dki-gene-label"]["main_text_and_methods"] == "PIK3CA E545K",
                "DKI discrepancy changed"),
        require(discrepancies["mcf7-corrected-allele-description"]["main_text_corrected"]
                == "three wild-type PIK3CA alleles"
                and discrepancies["mcf7-corrected-allele-description"]["table_s1_corrected"]
                == "two PIK3CA E545E knock-in alleles", "MCF7 allele discrepancy changed"),
        {"discrepancies": sorted(discrepancies), "unresolved": 3},
    )[-1])
    record("ledger_links", "fail_closed_rights", lambda: (
        require(rights["overall_status"] == "unresolved_fail_closed", "rights status not fail closed"),
        require(rights["article_and_supplement"]["research_reading_and_factual_metadata_extraction"] == "permitted",
                "reading/metadata permission mismatch"),
        require(rights["article_and_supplement"]["redistribution"] == "restricted", "article redistribution mismatch"),
        require(rights["article_and_supplement"]["derivative_model_rights"] == "unknown", "article derivative rights overclaimed"),
        require(rights["article_and_supplement"]["training_permission"] == "unknown_fail_closed", "article training not blocked"),
        require(rights["article_and_supplement"]["europepmc_isOpenAccess"] == "N", "Europe PMC OA status mismatch"),
        require(rights["ncbi_sequence_records"]["research_use"] == "permitted", "NCBI research use mismatch"),
        require(rights["ncbi_sequence_records"]["redistribution"] == "unknown"
                and rights["ncbi_sequence_records"]["derivative_model_rights"] == "unknown", "NCBI rights overclaimed"),
        require(rights["numeric_observation_files"]["raw_replicate_level_data_downloaded"] is False
                and rights["numeric_observation_files"]["figure_digitization_performed"] is False,
                "numeric acquisition/digitization incorrectly claimed"),
        require(rights["privacy_and_consent"]["restricted_data_accessed"] is False
                and rights["contact_receipt"]["author_contact_performed"] is False
                and rights["contact_receipt"]["rights_holder_contact_performed"] is False,
                "restricted access/contact incorrectly claimed"),
        require(load_json(PACKAGE / "sources/europepmc-26508629-metadata.json")["resultList"]["result"][0]["isOpenAccess"] == "N",
                "source metadata OA flag mismatch"),
        {"article_derivative_rights": "unknown", "article_training": "unknown_fail_closed", "europepmc_isOpenAccess": "N"},
    )[-1])


def validate_boundaries() -> None:
    variant = document("variant-context-ledger.json")
    qualification = variant["qualification"]
    record("q0q1_boundaries", "scientific_qualification_unqualified", lambda: (
        require(qualification["overall_status"] == "unqualified", "overall qualification overclaimed"),
        require(variant["preferred_context"]["qualification"] == "unqualified", "preferred context qualification overclaimed"),
        require(qualification["exact_reference_control_and_target_gate_passed"] is False, "Q1 gate incorrectly passed"),
        require(qualification["eligible_for_activity_fit"] is False
                and qualification["eligible_for_cell_rate_fit"] is False, "fit eligibility incorrectly enabled"),
        require(qualification["m1_integration_or_promotion"] == "not_performed", "M1 promotion incorrectly claimed"),
        require(qualification["q2_measurement_qualification"].startswith("not_started")
                and qualification["q3_cell_rate_qualification"].startswith("not_started")
                and qualification["q4_splits"] == "not_started", "later gate incorrectly started"),
        require(len(qualification["blockers"]) == 5, "qualification blockers missing"),
        require(variant["reference_and_variant_identity"]["transcript_declaration"]["article_declares_accession"] is False,
                "article transcript accession invented"),
        require(variant["reference_and_variant_identity"]["complete_assayed_clone_identity"]["state"] == "unknown",
                "complete assayed haplotype overclaimed"),
        require(variant["cached_structure_sequence_reconciliation"]["v777l_cached_sequence"]
                ["complete_assayed_clone_match"] == "unknown", "reference reconstruction equated to assayed clone"),
        {"overall_status": "unqualified", "blockers": len(qualification["blockers"]),
         "eligible_for_activity_fit": False, "eligible_for_cell_rate_fit": False},
    )[-1])
    record("q0q1_boundaries", "patient_and_clinical_release_boundaries", lambda: (
        require(variant["patient_and_clinical_boundaries"] == {
            "patient_genotype_verified": False, "ISPY1_1002_erbb2_genotype": "unknown",
            "ISPY1_transfer": "prohibited_no_verified_patient_ERBB2_genotype_or_assay_to_patient_linkage",
            "synthetic_ST_or_MRI_used_as_assay_truth": False, "clinical_release": False,
            "patient_specific_effect_claimed": False, "tissue_prediction_validated": False,
        }, "patient/clinical boundaries changed"),
        {"patient_genotype_verified": False, "ISPY1_transfer": "prohibited", "clinical_release": False},
    )[-1])
    present = sorted(path.name for path in PACKAGE.rglob("*") if path.is_file())
    forbidden = sorted(name for name in present if name in FORBIDDEN_Q2Q3_FILES)
    observation_arrays = sorted(relative(path) for path in PACKAGE.rglob("*")
                                if path.is_file() and path.suffix.lower() in {".csv", ".npz", ".npy"})
    record("q0q1_boundaries", "no_q2q3_observation_split_rate_or_model_artifacts", lambda: (
        require(not forbidden, "forbidden Q2-Q4 artifact present", forbidden),
        require(not observation_arrays, "observation/model array present", observation_arrays),
        {"forbidden_artifacts_present": 0, "observation_or_model_arrays_present": 0},
    )[-1])
    report = PACKAGE / "qualification-report.md"
    metrics["qualification_report_present"] = report.is_file()
    if report.is_file():
        def verify_report():
            text = report.read_text(encoding="utf-8")
            for required in ("Q0/Q1", "unqualified", "p.N427K", "20 ng/µL", "20 ng/mL",
                             "No Q2/Q3", "clinical_release=false"):
                require(required in text, "qualification report required statement missing", required)
            return {"path": report.name, "bytes": report.stat().st_size, "sha256": sha_file(report)}
        record("q0q1_boundaries", "qualification_report_scope", verify_report)


def dependency_path(relative_path: str) -> Path:
    path = (WORKSPACE / relative_path).resolve()
    require(path.is_relative_to(WORKSPACE.resolve()), "dependency escapes workspace", relative_path)
    return path


def validate_m0m1() -> None:
    manifest_path = M0_DIR / "manifest.json"
    manifest = load_json(manifest_path)
    st_manifest_path = ST_DIR / "manifest.json"
    st_manifest = load_json(st_manifest_path)
    structure_audit = load_json(M0_DIR / "structure-audit.json")
    scenario = load_json(dependency_path("experiments/protein-tissue-bridge/scenario.json"))
    record("m0m1_integrity", "m0_canonical_artifact_seal", lambda: (
        require(sealed_sha(manifest) == manifest["artifact_sha256"] == EXPECTED_M0_SEAL,
                "M0 canonical seal mismatch", sealed_sha(manifest)),
        require(canonical_sha(manifest) != sha_file(manifest_path), "canonical seal confused with raw manifest hash"),
        {"artifact_sha256": sealed_sha(manifest), "raw_manifest_sha256": sha_file(manifest_path),
         "seal_definition": "canonical JSON excluding artifact_sha256"},
    )[-1])
    for name, declared in manifest["artifacts"].items():
        def verify_artifact(name=name, declared=declared):
            path = M0_DIR / name
            require(path.is_file(), "M0 artifact missing", name)
            observed = {"bytes": path.stat().st_size, "sha256": sha_file(path)}
            require(observed == {"bytes": declared["bytes"], "sha256": declared["sha256"]},
                    "M0 artifact bytes/hash mismatch", {"name": name, **observed})
            return {"name": name, **observed}
        record("m0m1_integrity", f"m0_artifact:{name}", verify_artifact)
    metrics["m0_artifacts_verified"] = len(manifest["artifacts"])
    record("m0m1_integrity", "st_raw_manifest_and_canonical_seal", lambda: (
        require(sha_file(st_manifest_path) == manifest["source_st"]["file_sha256"] == EXPECTED_ST_RAW,
                "ST raw manifest hash mismatch", sha_file(st_manifest_path)),
        require(sealed_sha(st_manifest) == st_manifest["artifact_sha256"] == EXPECTED_ST_SEAL
                == manifest["source_st"]["artifact_sha256"], "ST canonical seal mismatch", sealed_sha(st_manifest)),
        require(manifest["config_identity"]["st_artifact_sha256"] == EXPECTED_ST_SEAL, "config ST dependency stale"),
        {"raw_manifest_sha256": sha_file(st_manifest_path), "artifact_sha256": sealed_sha(st_manifest)},
    )[-1])
    for name, declared in st_manifest["artifacts"].items():
        def verify_st_artifact(name=name, declared=declared):
            path = ST_DIR / name
            require(path.is_file(), "ST artifact missing", name)
            observed = {"bytes": path.stat().st_size, "sha256": sha_file(path)}
            require(observed == {"bytes": declared["bytes"], "sha256": declared["sha256"]},
                    "ST artifact bytes/hash mismatch", {"name": name, **observed})
            return {"name": name, **observed}
        record("m0m1_integrity", f"st_artifact:{name}", verify_st_artifact)
    metrics["st_artifacts_verified"] = len(st_manifest["artifacts"])
    dependency_specs = {
        "mri": "data/ispy1-tumor-seg/NIfTI-Files/images_bias-corrected_nifti/ISPY1_1002/ISPY1_1002_DCE_0001_N3.nii.gz",
        "mask": "data/ispy1-tumor-seg/NIfTI-Files/masks_stv_manual/ISPY1_1002.nii.gz",
        "scenario": "experiments/protein-tissue-bridge/scenario.json",
        "structure_index": "experiments/protein-structures/index.json",
    }
    for name, path_string in dependency_specs.items():
        def verify_dependency(name=name, path_string=path_string):
            path = dependency_path(path_string)
            require(path.is_file(), "dependency missing", path_string)
            digest = sha_file(path)
            require(digest == EXPECTED_DEPENDENCIES[name], "dependency hash mismatch", {name: digest})
            require(manifest["dependency_hashes"][name] == digest, "manifest dependency link stale", name)
            if name in {"mri", "mask"}:
                declared = manifest[f"source_{name}"]
                require(declared["relative"] == path_string and declared["sha256"] == digest
                        and declared["bytes"] == path.stat().st_size == st_manifest[f"source_{name}"]["bytes"],
                        "MRI/mask source declaration mismatch", name)
            elif name == "scenario":
                require(manifest["source_scenario"] == {"relative": path_string, "sha256": digest},
                        "scenario declaration mismatch")
            else:
                require(manifest["source_structure_index"]["relative"] == path_string
                        and manifest["source_structure_index"]["sha256"] == digest
                        and manifest["source_structure_index"]["bytes"] == path.stat().st_size,
                        "structure-index declaration mismatch")
            return {"name": name, "path": path_string, "bytes": path.stat().st_size, "sha256": digest}
        record("m0m1_integrity", f"dependency:{name}", verify_dependency)
    implementation = {}
    for name in CODE_FILES:
        def verify_implementation(name=name):
            path = dependency_path(f"src/onkorag/{name}")
            digest = sha_file(path)
            implementation[name] = digest
            require(manifest["implementation_hashes"][name] == digest
                    == manifest["config_identity"]["implementation_hashes"][name],
                    "M0 implementation is stale", {name: digest})
            return {"path": f"src/onkorag/{name}", "sha256": digest}
        record("m0m1_integrity", f"implementation:{name}", verify_implementation)
    record("m0m1_integrity", "st_implementation_and_dependencies", lambda: (
        require(sha_file(dependency_path("src/onkorag/workflows/ispy1_synthetic_st.py"))
                == st_manifest["implementation_sha256"] == st_manifest["dependency_hashes"]["implementation"],
                "ST implementation stale"),
        require(st_manifest["dependency_hashes"]["mri"] == EXPECTED_DEPENDENCIES["mri"]
                and st_manifest["dependency_hashes"]["mask"] == EXPECTED_DEPENDENCIES["mask"], "ST source dependency stale"),
        require(canonical_sha(st_manifest["dependency_hashes"]) == st_manifest["dependency_receipt_sha256"],
                "ST dependency receipt mismatch"),
        require(sha_file(dependency_path(st_manifest["reference_prior"]["path"]))
                == st_manifest["reference_prior"]["sha256"] == st_manifest["dependency_hashes"]["reference_prior"],
                "ST reference prior stale"),
        require(sha_file(dependency_path(st_manifest["source_descriptor"]["relative"]))
                == st_manifest["source_descriptor"]["sha256"], "ST source descriptor stale"),
        {"implementation_sha256": st_manifest["implementation_sha256"],
         "dependency_receipt_sha256": st_manifest["dependency_receipt_sha256"]},
    )[-1])
    record("m0m1_integrity", "m0_dependency_receipt", lambda: (
        require(canonical_sha(manifest["dependency_hashes"]) == manifest["dependency_receipt_sha256"]
                == "ab9ada84321864966fa981a9f9e4f556a9e86dfb229f8e08c0ecf6c0eb8a7039",
                "M0 dependency receipt mismatch"),
        require(all(manifest["dependency_hashes"][f"code_{index}"] == implementation[name]
                    for index, name in enumerate(CODE_FILES)), "M0 code dependency mapping mismatch"),
        {"dependency_receipt_sha256": canonical_sha(manifest["dependency_hashes"])},
    )[-1])
    def verify_config_identity():
        identity = {
            "schema_version": "talos.protein-tissue-bridge.v1", "scenario": scenario,
            "st_artifact_sha256": st_manifest["artifact_sha256"],
            "structure_audit_sha256": canonical_sha(structure_audit),
            "implementation_hashes": implementation,
        }
        require(identity["structure_audit_sha256"] == EXPECTED_AUDIT_CANONICAL
                == manifest["config_identity"]["structure_audit_sha256"], "structure audit canonical hash mismatch")
        require(identity["structure_audit_sha256"] != manifest["artifacts"]["structure-audit.json"]["sha256"],
                "canonical/raw structure-audit hashes confused")
        require(identity == manifest["config_identity"], "reconstructed config identity mismatch")
        config_hash = canonical_sha(identity)[:24]
        require(config_hash == manifest["config_hash"] == EXPECTED_CONFIG == M0_DIR.name,
                "config identity hash mismatch", config_hash)
        return {"config_hash": config_hash, "structure_audit_canonical_sha256": identity["structure_audit_sha256"],
                "structure_audit_raw_sha256": sha_file(M0_DIR / "structure-audit.json")}
    record("m0m1_integrity", "reconstructed_config_identity", verify_config_identity)
    record("m0m1_integrity", "m0m1_scientific_mode_unchanged", lambda: (
        require(manifest["mode"] == "assumed_scenario" == scenario["mode"], "M0 mode mismatch"),
        require(manifest["eligible_for_training"] is False and scenario["eligible_for_training"] is False
                and st_manifest["eligible_for_training"] is False and structure_audit["eligible_for_training"] is False,
                "training eligibility changed"),
        require(manifest["clinical_release"] is False and scenario["clinical_release"] is False
                and st_manifest["clinical_release"] is False and structure_audit["clinical_release"] is False,
                "clinical release changed"),
        require(manifest["biological_validation_status"] == "not_run", "biological validation overclaimed"),
        require(manifest["protein_sequence_context_structure"]["patient_genotype_verified"] is False
                and manifest["protein_sequence_context_structure"]["exact_context_qualified"] is False
                and manifest["protein_sequence_context_structure"]["functional_assay_receipt"] == "unavailable"
                and manifest["protein_sequence_context_structure"]["model_receipt"] == "not_fitted",
                "functional qualification overclaimed"),
        require("functional_assay_unqualified" in manifest["unavailable_reasons"], "functional blocker removed"),
        require(manifest["source_files_modified"] is False and st_manifest["source_files_modified"] is False,
                "source modification flag mismatch"),
        require(st_manifest["synthetic"] is True and st_manifest["observed_transcriptomes"] == 0,
                "synthetic ST incorrectly treated as observed"),
        {"mode": "assumed_scenario", "eligible_for_training": False, "clinical_release": False,
         "functional_assay_receipt": "unavailable", "patient_genotype_verified": False},
    )[-1])
    metrics["historical_m0m1_tests_rerun"] = False
    metrics["historical_test_pass_count_claimed"] = None


def snapshot_inputs() -> dict[str, str]:
    paths = {path for root in (PACKAGE, M0_DIR, ST_DIR) for path in root.rglob("*") if path.is_file()}
    paths.discard(RECEIPT)
    for name in CODE_FILES:
        paths.add(dependency_path(f"src/onkorag/{name}"))
    paths.add(dependency_path("src/onkorag/workflows/ispy1_synthetic_st.py"))
    for name in (
        "data/ispy1-tumor-seg/NIfTI-Files/images_bias-corrected_nifti/ISPY1_1002/ISPY1_1002_DCE_0001_N3.nii.gz",
        "data/ispy1-tumor-seg/NIfTI-Files/masks_stv_manual/ISPY1_1002.nii.gz",
        "experiments/protein-tissue-bridge/scenario.json", "experiments/protein-structures/index.json",
    ):
        paths.add(dependency_path(name))
    return {relative(path): sha_file(path) for path in sorted(paths)}


def write_receipt(started_at: str) -> dict[str, Any]:
    groups = []
    for group in dict.fromkeys(check["group"] for check in checks):
        selected = [check for check in checks if check["group"] == group]
        failed = sum(check["status"] == "failed" for check in selected)
        groups.append({"group": group, "total": len(selected),
                       "passed": len(selected) - failed, "failed": failed,
                       "status": "passed" if failed == 0 else "failed"})
    failed = sum(check["status"] == "failed" for check in checks)
    receipt = {
        "schema_version": "talos.q0q1.validation-receipt.v1",
        "started_at": started_at,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "status": "passed" if failed == 0 and checks else "failed",
        "scope": "Q0/Q1 package integrity and fail-closed boundaries plus read-only M0/M1 dependency verification",
        "qualification": "unqualified",
        "scientific_qualification_not_changed_by_integrity_pass": True,
        "validator": {"path": Path(__file__).name, "sha256": sha_file(Path(__file__).resolve()),
                      "python": sys.version.split()[0], "pikepdf": package_version("pikepdf")},
        "totals": {"checks": len(checks), "passed": len(checks) - failed, "failed": failed,
                   "groups": len(groups),
                   "groups_passed": sum(group["status"] == "passed" for group in groups),
                   "groups_failed": sum(group["status"] == "failed" for group in groups)},
        "observed_metrics": metrics,
        "test_execution": {
            "historical_m0m1_test_suite_rerun_during_q0q1": False,
            "historical_test_pass_count_claimed": None,
            "note": "Historical M0/M1 tests were not rerun; this receipt reports only the checks listed here.",
        },
        "scope_exclusions": [
            "no activity or cell-rate fitting", "no observation CSV, digitization, splits, or SBC",
            "no training, folding, GPU work, deployment, or provider calls",
            "no restricted access, author/rights-holder contact, or new downloads",
            "no source-data modification, M1 integration/promotion, or Git commit",
        ],
        "groups": groups,
        "checks": checks,
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    started_at = datetime.now(timezone.utc).isoformat()
    before = snapshot_inputs()
    run_group("json_parsing", validate_json_parsing)
    run_group("source_integrity", validate_sources)
    run_group("pdf_integrity", validate_pdfs)
    run_group("sequence_integrity", validate_sequences)
    run_group("ledger_links", validate_ledgers)
    run_group("q0q1_boundaries", validate_boundaries)
    run_group("m0m1_integrity", validate_m0m1)
    def verify_unchanged():
        after = snapshot_inputs()
        changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
        require(not changed, "validation modified a protected input", changed)
        metrics["protected_input_files_unchanged"] = len(before)
        return {"protected_input_files_unchanged": len(before), "only_permitted_output": RECEIPT.name}
    record("read_only_integrity", "all_inputs_byte_identical_after_validation", verify_unchanged)
    receipt = write_receipt(started_at)
    print(json.dumps({"status": receipt["status"], "totals": receipt["totals"],
                      "observed_metrics": metrics, "receipt": str(RECEIPT)}, indent=2))
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    start = datetime.now(timezone.utc).isoformat()
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as fatal_error:
        checks.append({"group": "validator_runtime", "name": "unhandled_exception", "status": "failed",
                       "error": {"type": type(fatal_error).__name__, "message": str(fatal_error),
                                 "traceback": traceback.format_exc()}})
        failed_receipt = write_receipt(start)
        print(json.dumps({"status": "failed", "totals": failed_receipt["totals"],
                          "fatal_error": str(fatal_error), "receipt": str(RECEIPT)}, indent=2))
        raise SystemExit(1)
