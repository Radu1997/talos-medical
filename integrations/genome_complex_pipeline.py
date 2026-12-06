"""Materialize molecular evidence and attach a fold result to its record."""
import argparse
import hashlib
import math
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from .allele_window import build_allele_window
from .cds_product import translate_cds_product


_CHAIN_ID = re.compile(r"^[A-Za-z]$")
_EDIT_KEYS = {"chromosome", "assembly", "pos1", "ref", "alt", "strand", "mapping_source", "offset0"}
_REGULATORY_KEYS = {"reference_sha256", "alternate_sha256", "ontology_terms", "output_type",
                    "interval_length", "mean_absolute_track_difference", "source", "assembly",
                    "chromosome", "pos1", "ref", "alt"}


def _fail(message):
    raise ValueError(message)


def _require(condition, message):
    if not condition:
        _fail(message)


def _nonempty(value, name):
    _require(isinstance(value, str) and bool(value.strip()), f"{name} must be nonempty text")
    return value


def _integer(value, name, minimum=0):
    _require(type(value) is int and value >= minimum, f"{name} must be an integer >= {minimum}")
    return value


def _validate_locus(manifest):
    _require(isinstance(manifest, dict), "manifest must be an object")
    _nonempty(manifest.get("assembly"), "assembly")
    _nonempty(manifest.get("chromosome"), "chromosome")
    _integer(manifest.get("start0"), "start0")
    _nonempty(manifest.get("reference"), "reference")
    _integer(manifest.get("pos1"), "pos1", 1)
    _nonempty(manifest.get("ref"), "ref")
    _nonempty(manifest.get("alt"), "alt")
    _nonempty(manifest.get("source"), "source")
    context = manifest.get("specimen_context")
    if context is not None:
        _require(isinstance(context, dict), "specimen_context must be an object when present")
    _require(manifest["pos1"] > manifest["start0"], "pos1 must lie after start0")
    _require(manifest["pos1"] - 1 - manifest["start0"] < len(manifest["reference"]),
             "pos1 lies outside the supplied reference segment")
    offset = manifest["pos1"] - 1 - manifest["start0"]
    _require(manifest["reference"][offset:offset + len(manifest["ref"])] == manifest["ref"],
             "ref does not match the supplied forward reference segment")


def _validate_products(manifest):
    products = manifest.get("products")
    _require(isinstance(products, list) and products, "products must be a nonempty list")
    chains = {}
    edited = 0
    for index, product in enumerate(products):
        label = f"products[{index}]"
        _require(isinstance(product, dict), f"{label} must be an object")
        chain_id = product.get("chain_id")
        _require(isinstance(chain_id, str) and _CHAIN_ID.fullmatch(chain_id) is not None,
                 f"{label}.chain_id must be one ASCII letter")
        _require(chain_id not in chains, f"duplicate chain_id {chain_id}")
        for key in ("transcript_id", "protein_id", "cds", "reference_protein", "transcript_source"):
            _nonempty(product.get(key), f"{label}.{key}")
        edit = product.get("edit")
        if edit is not None:
            edited += 1
            _require(isinstance(edit, dict), f"{label}.edit must be an object")
            _require(set(edit) == _EDIT_KEYS, f"{label}.edit has missing or unsupported keys")
            for edit_key, locus_key in (("chromosome", "chromosome"), ("assembly", "assembly"),
                                        ("pos1", "pos1"), ("ref", "ref"), ("alt", "alt")):
                _require(edit[edit_key] == manifest[locus_key],
                         f"{label}.edit.{edit_key} differs from the locus")
            _require(edit["strand"] in ("+", "-"), f"{label}.edit.strand must be '+' or '-'")
            _nonempty(edit["mapping_source"], f"{label}.edit.mapping_source")
            _integer(edit["offset0"], f"{label}.edit.offset0")
        chains[chain_id] = product
    _require(edited > 0, "at least one edited product is required")
    return chains


def _validate_complexes(manifest, chains):
    complexes = manifest.get("complexes")
    _require(isinstance(complexes, list) and complexes, "complexes must be a nonempty list")
    seen = set()
    selected = set()
    for index, complex_spec in enumerate(complexes):
        label = f"complexes[{index}]"
        _require(isinstance(complex_spec, dict), f"{label} must be an object")
        ids = complex_spec.get("chain_ids")
        _require(isinstance(ids, list) and len(ids) >= 2, f"{label}.chain_ids must contain at least two IDs")
        _require(all(isinstance(chain_id, str) for chain_id in ids), f"{label} chain IDs must be text")
        _require(len(set(ids)) == len(ids), f"{label} contains duplicate chain IDs")
        _require(all(chain_id in chains for chain_id in ids), f"{label} selects an unknown chain")
        _nonempty(complex_spec.get("evidence_source"), f"{label}.evidence_source")
        key = tuple(sorted(ids))
        _require(key not in seen, f"duplicate complex {list(key)}")
        seen.add(key)
        selected.update(ids)
    return list(complexes), selected


def _validate_regulatory_annotation(manifest, window):
    annotation = manifest.get("regulatory_annotation")
    if annotation is None:
        return None
    _require(isinstance(annotation, dict), "regulatory_annotation must be an object when present")
    _require(set(annotation) == _REGULATORY_KEYS,
             "regulatory_annotation has missing or unsupported keys")
    for key in ("reference_sha256", "alternate_sha256", "source", "assembly", "chromosome", "ref", "alt"):
        _nonempty(annotation.get(key), f"regulatory_annotation.{key}")
    _require(annotation["source"] == "AlphaGenome", "regulatory_annotation.source must be AlphaGenome")
    for key in ("assembly", "chromosome", "pos1", "ref", "alt"):
        _require(annotation[key] == manifest[key], f"regulatory_annotation.{key} differs from the locus")
    _require(annotation["output_type"] == "RNA_SEQ", "regulatory_annotation.output_type must be RNA_SEQ")
    context = manifest.get("specimen_context")
    _require(isinstance(context, dict) and isinstance(context.get("ontology_term"), str)
             and bool(context["ontology_term"].strip()),
             "regulatory_annotation requires specimen_context.ontology_term")
    _require(annotation["ontology_terms"] == [context["ontology_term"]],
             "regulatory_annotation.ontology_terms must contain only specimen_context.ontology_term")
    _integer(annotation["interval_length"], "regulatory_annotation.interval_length", 1)
    _require(annotation["interval_length"] == 16384, "regulatory_annotation.interval_length must be 16384")
    difference = annotation["mean_absolute_track_difference"]
    _require(type(difference) in (int, float) and math.isfinite(difference) and difference >= 0,
             "regulatory_annotation.mean_absolute_track_difference must be finite and >= 0")
    for key, sequence in (("reference_sha256", window["reference"]),
                          ("alternate_sha256", window["alternate"])):
        actual = hashlib.sha256(sequence.encode("ascii")).hexdigest()
        _require(annotation[key] == actual, f"regulatory_annotation.{key} does not match the window DNA")
    recorded = dict(annotation)
    recorded["result_origin"] = "recorded AlphaGenome RNA_SEQ prediction, not measured expression"
    recorded["sequence_origin"] = "locally materialized allele windows; digests verified, not prediction-derived"
    recorded["uploaded_by_materializer"] = False
    return recorded


def _sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_fasta(path, records):
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for name, sequence in records:
            handle.write(f">{name}\n")
            for offset in range(0, len(sequence), 80):
                handle.write(sequence[offset:offset + 80] + "\n")


def _candidate_document(candidate_id, ids, products, peptides):
    return {
        "version": 1,
        "sequences": [
            {"protein": {"id": chain_id, "sequence": peptides[chain_id], "msa": "empty"}}
            for chain_id in ids
        ],
    }


def materialize(manifest, output_dir):
    """Validate one reviewed locus manifest and materialize local sequence/Boltz inputs."""
    _validate_locus(manifest)
    products = _validate_products(manifest)
    complexes, selected = _validate_complexes(manifest, products)
    destination = Path(output_dir).expanduser()
    _require(not destination.exists(), f"output directory already exists: {destination}")
    _require(destination.parent.exists() and destination.parent.is_dir(), "output parent must exist")

    window = build_allele_window(manifest["reference"], manifest["assembly"], manifest["start0"],
                                 manifest["pos1"], manifest["ref"], manifest["alt"])
    regulatory_annotation = _validate_regulatory_annotation(manifest, window)
    peptides = {}
    for chain_id in sorted(products):
        product = products[chain_id]
        edit = None
        if product.get("edit") is not None:
            edit_data = product["edit"]
            ref = edit_data["ref"]
            alt = edit_data["alt"]
            if ref == "-" or alt == "-":
                raise ValueError("Coding edits must be single-base substitutions")
            if len(ref) != 1 or len(alt) != 1:
                raise ValueError("Coding edits must be single-base substitutions")
            if not isinstance(edit_data["pos1"], int) or isinstance(edit_data["pos1"], bool):
                raise ValueError("Coding edit pos1 must be an integer")
            if edit_data["strand"] == "-":
                ref = ref.translate(str.maketrans("ACGT","TGCA"))
                alt = alt.translate(str.maketrans("ACGT","TGCA"))
            edit = (edit_data["offset0"],ref,alt)
        peptides[chain_id] = translate_cds_product(
            product["cds"], product["reference_protein"], product["transcript_id"],
            product["protein_id"], edit=edit)

    parent = destination.parent.resolve()
    temporary = Path(tempfile.mkdtemp(prefix=f".{destination.name}.tmp-", dir=parent))
    try:
        candidates_dir = temporary / "candidates"
        candidates_dir.mkdir()
        _write_fasta(temporary / "reference.fasta", [("reference", window["reference"])])
        _write_fasta(temporary / "alternate.fasta", [("alternate", window["alternate"])])
        _write_fasta(temporary / "peptides.fasta",
                     [(f"{chain_id}|{products[chain_id]['protein_id']}", peptides[chain_id])
                      for chain_id in sorted(products)])

        candidate_records = []
        canonical_documents = {}
        for index, complex_spec in enumerate(complexes, 1):
            ids = sorted(complex_spec["chain_ids"])
            if not any(products[chain_id].get("edit") is not None for chain_id in ids):
                raise ValueError("Each complex must contain an edited chain")
            candidate_id = f"candidate_{index:03d}"
            ordered_ids = sorted(ids, key=lambda i: (peptides[i], i))
            ordered_sequences = [peptides[i] for i in ordered_ids]
            canonical_ids = [chr(ord('A') + k) if k < 26 else chr(ord('a') + k - 26) for k in range(len(ordered_ids))]
            model_to_original = dict(zip(canonical_ids, ordered_ids))
            identity_payload = json.dumps(ordered_sequences, separators=(',', ':')).encode('utf-8')
            identity = hashlib.sha256(identity_payload).hexdigest()
            if identity not in canonical_documents:
                document = _candidate_document(candidate_id, canonical_ids, products,
                                               {canonical_id: sequence for canonical_id, sequence
                                                in zip(canonical_ids, ordered_sequences)})
                payload = json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")
                content_hash = hashlib.sha256(payload + b"\n").hexdigest()
                path = candidates_dir / f"{content_hash}.yaml"
                path.write_bytes(payload + b"\n")
                canonical_documents[identity] = (content_hash, str(path.relative_to(temporary)))
            content_hash, relative_path = canonical_documents[identity]
            candidate_records.append({
                "candidate_id": candidate_id, "chain_ids": ids,
                "evidence_source": complex_spec["evidence_source"],
                "peptide_multiset_sha256": identity,
                "model_chain_to_original_chain_ids": model_to_original,
                "content_sha256": content_hash, "path": relative_path,
            })

        report = {
            "source": manifest["source"],
            "assembly": manifest["assembly"], "chromosome": manifest["chromosome"],
            "start0": manifest["start0"], "pos1": manifest["pos1"],
            "ref": manifest["ref"], "alt": manifest["alt"],
            "sequence_hypotheses": {
                "reference_window": {key: window[key] for key in
                                     ("window_start0", "variant_offset0", "width", "assembly", "observed")},
                "chains": {chain_id: {"transcript_id": products[chain_id]["transcript_id"],
                                      "protein_id": products[chain_id]["protein_id"],
                                      "transcript_source": products[chain_id]["transcript_source"],
                                      "state": "edited" if products[chain_id].get("edit") is not None else "reference",
                                      "edit": products[chain_id].get("edit")}
                           for chain_id in sorted(products)},
            },
            "specimen_context": manifest.get("specimen_context"),
            "regulatory_annotation": regulatory_annotation,
            "candidates": candidate_records,
            "binding_measurements": None,
            "fold_confidence": "unavailable until a real fold is run",
            "inference_launched": False,
        }
        (temporary / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                                encoding="utf-8")
        artifacts = {path.name: str(destination / path.name) for path in temporary.iterdir() if path.is_file()}
        artifacts["candidates"] = sorted({str(destination / record["path"]) for record in candidate_records})
        artifacts["sha256"] = {str(path.relative_to(temporary)): _sha256(path)
                               for path in sorted(temporary.rglob("*")) if path.is_file()}
        os.replace(temporary, destination)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return {"output_dir": str(destination), "artifacts": artifacts, "report": report}


def attach_fold_result(report_path, fold_dir, candidate_id):
    """Attach one verified Boltz result to its exact candidate without implying binding."""
    report_path = Path(report_path).resolve()
    fold_dir = Path(fold_dir).resolve()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    verification = json.loads((fold_dir / "verification.json").read_text(encoding="utf-8"))
    execution = json.loads((fold_dir / "execution.json").read_text(encoding="utf-8"))
    _require(execution.get("status") == "completed", "Boltz execution is not completed")
    input_hash = execution.get("input_sha256")
    _require(isinstance(input_hash, str) and input_hash == verification.get("input_sha256"),
             "Boltz execution and verification input hashes differ")
    candidates = [item for item in report.get("candidates", [])
                  if item.get("candidate_id") == candidate_id]
    _require(len(candidates) == 1, "Exactly one report candidate is required")
    candidate = candidates[0]
    candidate_path = (report_path.parent / candidate["path"]).resolve()
    _require(candidate_path.is_relative_to(report_path.parent) and candidate_path.is_file(),
             "Candidate input is outside the report directory or missing")
    _require(_sha256(candidate_path) == candidate.get("content_sha256"),
             "Candidate input content hash does not match the report")
    byte_identical = _sha256(candidate_path) == input_hash
    submitted_path = candidate_path if byte_identical else fold_dir / "submitted-input.yaml"
    _require(submitted_path.is_file() and _sha256(submitted_path) == input_hash,
             "Boltz result does not match a retained submitted input")

    def protein_sequences(document):
        _require(isinstance(document, dict) and document.get("version") == 1
                 and isinstance(document.get("sequences"), list), "Invalid Boltz input document")
        by_chain = {}
        by_sequence = {}
        for row in document["sequences"]:
            protein = row.get("protein") if isinstance(row, dict) else None
            _require(isinstance(protein, dict) and protein.get("msa") == "empty"
                     and isinstance(protein.get("id"), str)
                     and isinstance(protein.get("sequence"), str) and protein["sequence"],
                     "Invalid Boltz protein record")
            chain, sequence = protein["id"], protein["sequence"]
            _require(chain not in by_chain and sequence not in by_sequence,
                     "Boltz chain mapping requires unique chains and sequences")
            by_chain[chain] = sequence
            by_sequence[sequence] = chain
        _require(bool(by_chain), "Boltz input contains no proteins")
        return by_chain, by_sequence

    candidate_chains, _ = protein_sequences(json.loads(candidate_path.read_text(encoding="utf-8")))
    submitted_chains, submitted_sequences = protein_sequences(json.loads(submitted_path.read_text(encoding="utf-8")))
    _require(set(submitted_chains.values()) == set(candidate_chains.values()),
             "Submitted Boltz sequences differ from the report candidate")
    chain_mapping = {chain: submitted_sequences[sequence]
                     for chain, sequence in candidate_chains.items()}
    submitted_to_candidate = {submitted: candidate for candidate, submitted in chain_mapping.items()}
    _require(verification.get("lengths") == {chain: len(sequence)
             for chain, sequence in submitted_chains.items()},
             "Verified Boltz chain lengths differ from the submitted input")
    iptm = verification.get("iptm")
    _require(type(iptm) in (int, float) and math.isfinite(iptm) and 0 <= iptm <= 1,
             "Boltz ipTM must be finite and between zero and one")
    shape = verification.get("pae_shape")
    _require(isinstance(shape, list) and len(shape) == 2
             and all(type(value) is int and value > 0 for value in shape)
             and shape[0] == shape[1], "Boltz PAE shape must be square and nonempty")
    _require(type(verification.get("plddt_values")) is int
             and verification["plddt_values"] == shape[0] == sum(map(len, submitted_chains.values())),
             "Boltz confidence dimensions must match the submitted proteins")
    relative_structure = Path(str(verification.get("structure", "")).replace("\\", "/"))
    _require(not relative_structure.is_absolute() and ".." not in relative_structure.parts,
             "Boltz structure path must remain inside the fold directory")
    structure = (fold_dir / relative_structure).resolve()
    _require(structure.is_relative_to(fold_dir) and structure.is_file(),
             "Verified Boltz structure is missing")
    for name in ("pae_input_model_0.npz", "plddt_input_model_0.npz"):
        _require(any(structure.parent.glob(name)), f"Verified Boltz artifact is missing: {name}")
    fold = {
        "status": "completed",
        "method": "Boltz",
        "iptm": iptm,
        "pair_chains_iptm": verification.get("pair_chains_iptm"),
        "pae_shape": shape,
        "plddt_values": verification["plddt_values"],
        "input_sha256": input_hash,
        "input_relation": "byte_identical" if byte_identical else "exact_sequence_match_with_chain_remapping",
        "submitted_input": os.path.relpath(submitted_path, report_path.parent),
        "submitted_chain_to_candidate_chain_ids": submitted_to_candidate,
        "structure": os.path.relpath(structure, report_path.parent),
        "interpretation": "Predicted interface confidence only; physical binding and clinical benefit are not established.",
    }
    if candidate.get("fold") not in (None, fold):
        raise ValueError("A different fold is already attached to this candidate")
    candidate["fold"] = fold
    report["inference_launched"] = True
    report["fold_confidence"] = "Candidate-specific Boltz metrics attached; not clinical evidence."
    report["binding_measurements"] = None
    temporary = report_path.with_suffix(report_path.suffix + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, report_path)
    return candidate


def main(argv=None):
    parser = argparse.ArgumentParser(description="Materialize reviewed genome complex evidence locally.")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args(argv)
    with args.manifest.open("r", encoding="utf-8") as handle:
        manifest = json.load(handle)
    result = materialize(manifest, args.output_dir)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
