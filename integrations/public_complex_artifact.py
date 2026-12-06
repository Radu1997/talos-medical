"""Build a validated, chain-aware artifact from a completed public Boltz complex.

The converter only supports exact sequence matches with an explicit chain remapping.
It never infers a mapping from chain order and never emits a partial artifact after
validation fails. Coordinates and confidence values describe a structural hypothesis,
not observed binding, patient-specific evidence, or clinical benefit.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
from typing import Any

import numpy as np


class PublicComplexArtifactError(ValueError):
    """Raised when source identity, sequence, shape, or metric validation fails."""


_AMINO_ACID_3_TO_1 = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C",
    "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I",
    "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P",
    "SER": "S", "THR": "T", "TRP": "W", "TYR": "Y", "VAL": "V",
}
_SEQUENCE_RE = re.compile(r"[ACDEFGHIKLMNPQRSTVWY]+")
_SHA256_RE = re.compile(r"[0-9a-f]{64}")
# Boltz writes fewer decimal places to mmCIF than it stores in the NPZ.
_PLDDT_CIF_TOLERANCE = 1e-3


def _fail(message: str) -> None:
    raise PublicComplexArtifactError(message)


def _dict(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        _fail(f"{label} must be an object")
    return value


def _list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        _fail(f"{label} must be an array")
    return value


def _finite_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"{label} must be numeric")
    result = float(value)
    if not math.isfinite(result):
        _fail(f"{label} must be finite")
    return result


def _score(value: Any, label: str) -> float:
    result = _finite_number(value, label)
    if not 0.0 <= result <= 1.0:
        _fail(f"{label} must be between 0 and 1")
    return result


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PublicComplexArtifactError(f"Cannot read JSON source {path}: {exc}") from exc
    return _dict(value, str(path))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise PublicComplexArtifactError(f"Cannot hash source {path}: {exc}") from exc
    return digest.hexdigest()


def _declared_sha256(value: Any, actual: str, label: str) -> None:
    if not isinstance(value, str) or _SHA256_RE.fullmatch(value) is None:
        _fail(f"{label} is not a lowercase SHA-256 digest")
    if value != actual:
        _fail(f"{label} does not match the file content")


def _resolve(base: Path, value: Any, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        _fail(f"{label} must be a non-empty path")
    path = Path(value.replace("\\", "/"))
    return (path if path.is_absolute() else base / path).resolve()


def _read_sequences(path: Path) -> tuple[list[str], dict[str, str]]:
    document = _read_json(path)
    if document.get("version") != 1:
        _fail(f"Unsupported sequence input version in {path}")
    entries = _list(document.get("sequences"), f"sequences in {path}")
    if not entries:
        _fail(f"No sequences in {path}")
    order: list[str] = []
    sequences: dict[str, str] = {}
    for index, entry in enumerate(entries):
        protein = _dict(_dict(entry, f"sequence entry {index}").get("protein"),
                        f"protein entry {index}")
        chain_id = protein.get("id")
        sequence = protein.get("sequence")
        if not isinstance(chain_id, str) or not chain_id or chain_id in sequences:
            _fail(f"Invalid or duplicate chain ID at sequence entry {index}")
        if not isinstance(sequence, str) or _SEQUENCE_RE.fullmatch(sequence) is None:
            _fail(f"Invalid protein sequence for chain {chain_id}")
        order.append(chain_id)
        sequences[chain_id] = sequence
    return order, sequences


def _select_candidate(report: dict[str, Any], candidate_id: str) -> dict[str, Any]:
    matches = [entry for entry in _list(report.get("candidates"), "report candidates")
               if isinstance(entry, dict) and entry.get("candidate_id") == candidate_id]
    if len(matches) != 1:
        _fail(f"Expected exactly one report entry for {candidate_id}")
    return matches[0]


def _load_npz_array(path: Path, key: str) -> np.ndarray:
    try:
        with np.load(path, allow_pickle=False) as archive:
            if key not in archive.files:
                _fail(f"Missing {key} array in {path}")
            array = np.array(archive[key], copy=True)
    except PublicComplexArtifactError:
        raise
    except (OSError, ValueError) as exc:
        raise PublicComplexArtifactError(f"Cannot read array {path}: {exc}") from exc
    if not np.issubdtype(array.dtype, np.number) or np.issubdtype(array.dtype, np.complexfloating):
        _fail(f"Array {key} must have a real numeric dtype")
    return array


def _array_statistics(array: np.ndarray) -> dict[str, Any]:
    return {
        "count": int(array.size),
        "min": float(np.min(array)),
        "max": float(np.max(array)),
        "mean": float(np.mean(array, dtype=np.float64)),
    }


def _read_ca_residues(
    structure_path: Path,
    submitted_order: list[str],
    submitted_sequences: dict[str, str],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    try:
        import gemmi
    except ImportError as exc:
        raise PublicComplexArtifactError("gemmi is required to read the Boltz mmCIF") from exc
    try:
        structure = gemmi.read_structure(str(structure_path))
    except (OSError, RuntimeError, ValueError) as exc:
        raise PublicComplexArtifactError(f"Cannot parse structure {structure_path}: {exc}") from exc
    if len(structure) != 1:
        _fail("Expected exactly one structural model")
    model = structure[0]
    if [chain.name for chain in model] != submitted_order:
        _fail("Structure chain IDs or order do not match submitted input")

    residues: list[dict[str, Any]] = []
    lengths: dict[str, int] = {}
    for chain_index, chain in enumerate(model):
        expected_sequence = submitted_sequences[chain.name]
        if len(chain) != len(expected_sequence):
            _fail(f"Structure length mismatch for submitted chain {chain.name}")
        observed: list[str] = []
        lengths[chain.name] = len(chain)
        for residue_index, residue in enumerate(chain):
            ca_atoms = [atom for atom in residue if atom.name.strip() == "CA"]
            if len(ca_atoms) != 1:
                _fail(f"Expected one CA at {chain.name}:{residue.seqid.num}")
            if residue.seqid.num != residue_index + 1 or str(residue.seqid.icode).strip():
                _fail(f"Non-contiguous or insertion-coded residue at {chain.name}:{residue.seqid.num}")
            amino_acid = _AMINO_ACID_3_TO_1.get(residue.name)
            if amino_acid is None:
                _fail(f"Non-standard amino acid {residue.name} at {chain.name}:{residue.seqid.num}")
            observed.append(amino_acid)
            atom = ca_atoms[0]
            xyz = [float(atom.pos.x), float(atom.pos.y), float(atom.pos.z)]
            if not all(math.isfinite(value) for value in xyz):
                _fail(f"Non-finite CA coordinate at {chain.name}:{residue.seqid.num}")
            cif_plddt = _finite_number(atom.b_iso, f"CIF pLDDT at {chain.name}:{residue.seqid.num}")
            if not 0.0 <= cif_plddt <= 100.0:
                _fail(f"CIF pLDDT out of range at {chain.name}:{residue.seqid.num}")
            residues.append({
                "index0": len(residues),
                "chain_index": chain_index,
                "submitted_chain_id": chain.name,
                "residue_index0": residue_index,
                "residue_number": residue.seqid.num,
                "amino_acid": amino_acid,
                "residue_name": residue.name,
                "xyz": xyz,
                "_cif_plddt": cif_plddt,
            })
        if "".join(observed) != expected_sequence:
            _fail(f"Structure sequence mismatch for submitted chain {chain.name}")
    return residues, lengths


def _validate_pair_metrics(
    confidence: dict[str, Any], submitted_order: list[str]
) -> tuple[dict[str, dict[str, float]], dict[str, float], list[dict[str, Any]]]:
    raw_pairs = _dict(confidence.get("pair_chains_iptm"), "confidence pair_chains_iptm")
    raw_chain_ptm = _dict(confidence.get("chains_ptm"), "confidence chains_ptm")
    expected_indices = {str(index) for index in range(len(submitted_order))}
    if set(raw_pairs) != expected_indices or set(raw_chain_ptm) != expected_indices:
        _fail("Confidence chain indices do not match submitted chains")

    pair_scores: dict[str, dict[str, float]] = {}
    pair_metrics: list[dict[str, Any]] = []
    for row_index, row_chain in enumerate(submitted_order):
        raw_row = _dict(raw_pairs[str(row_index)], f"pair_chains_iptm row {row_index}")
        if set(raw_row) != expected_indices:
            _fail(f"Confidence pair columns do not match submitted chains in row {row_index}")
        pair_scores[row_chain] = {}
        for column_index, column_chain in enumerate(submitted_order):
            value = _score(raw_row[str(column_index)],
                           f"pair_chains_iptm[{row_index}][{column_index}]")
            pair_scores[row_chain][column_chain] = value
            pair_metrics.append({
                "row_chain_index": row_index,
                "column_chain_index": column_index,
                "row_submitted_chain_id": row_chain,
                "column_submitted_chain_id": column_chain,
                "iptm": value,
            })
    chain_ptm = {
        chain_id: _score(raw_chain_ptm[str(index)], f"chains_ptm[{index}]")
        for index, chain_id in enumerate(submitted_order)
    }
    return pair_scores, chain_ptm, pair_metrics


def build_public_complex_artifact(
    report_path: str | os.PathLike[str], *, candidate_id: str = "candidate_001"
) -> dict[str, Any]:
    """Load and cross-validate one public complex, returning a JSON-safe artifact."""

    report_file = Path(report_path).resolve()
    report_dir = report_file.parent
    report = _read_json(report_file)
    candidate = _select_candidate(report, candidate_id)
    candidate_file = _resolve(report_dir, candidate.get("path"), "candidate path")
    fold = _dict(candidate.get("fold"), "candidate fold")
    submitted_file = _resolve(report_dir, fold.get("submitted_input"), "submitted input path")
    structure_file = _resolve(report_dir, fold.get("structure"), "structure path")
    fold_dir = submitted_file.parent
    prediction_dir = structure_file.parent
    model_stem = structure_file.stem
    paths = {
        "report": report_file,
        "candidate_input": candidate_file,
        "submitted_input": submitted_file,
        "verification": fold_dir / "verification.json",
        "execution": fold_dir / "execution.json",
        "structure": structure_file,
        "pae": prediction_dir / f"pae_{model_stem}.npz",
        "plddt": prediction_dir / f"plddt_{model_stem}.npz",
        "confidence": prediction_dir / f"confidence_{model_stem}.json",
    }
    hashes = {role: _sha256(path) for role, path in paths.items()}

    _declared_sha256(candidate.get("content_sha256"), hashes["candidate_input"],
                     "candidate content_sha256")
    _declared_sha256(fold.get("input_sha256"), hashes["submitted_input"],
                     "candidate fold input_sha256")

    submitted_order, submitted_sequences = _read_sequences(submitted_file)
    candidate_order, candidate_sequences = _read_sequences(candidate_file)
    submitted_to_candidate = _dict(
        fold.get("submitted_chain_to_candidate_chain_ids"),
        "submitted_chain_to_candidate_chain_ids",
    )
    if fold.get("status") != "completed":
        _fail("Candidate fold is not completed")
    if fold.get("input_relation") != "exact_sequence_match_with_chain_remapping":
        _fail("Fold input relation is not an exact chain-remapped sequence match")
    if candidate.get("chain_ids") != candidate_order:
        _fail("Report candidate chain IDs do not match candidate input order")
    if set(submitted_to_candidate) != set(submitted_order):
        _fail("Submitted chain mapping keys do not match submitted input chains")
    if set(submitted_to_candidate.values()) != set(candidate_order):
        _fail("Submitted chain mapping is not a bijection onto candidate chains")
    for submitted_chain, candidate_chain in submitted_to_candidate.items():
        if submitted_sequences[submitted_chain] != candidate_sequences[candidate_chain]:
            _fail(f"Sequence mismatch for submitted chain {submitted_chain}")

    candidate_to_original = _dict(
        candidate.get("model_chain_to_original_chain_ids"),
        "model_chain_to_original_chain_ids",
    )
    if set(candidate_to_original) != set(candidate_order):
        _fail("Candidate-to-original chain mapping keys do not match candidate chains")
    original_ids = list(candidate_to_original.values())
    if any(not isinstance(chain_id, str) or not chain_id for chain_id in original_ids):
        _fail("Original biological chain IDs must be non-empty strings")
    if len(set(original_ids)) != len(original_ids):
        _fail("Candidate-to-original chain mapping is not one-to-one")

    verification = _read_json(paths["verification"])
    execution = _read_json(paths["execution"])
    confidence = _read_json(paths["confidence"])
    _declared_sha256(verification.get("input_sha256"), hashes["submitted_input"],
                     "verification input_sha256")
    _declared_sha256(execution.get("input_sha256"), hashes["submitted_input"],
                     "execution input_sha256")
    if execution.get("status") != "completed" or execution.get("returncode") != 0:
        _fail("Boltz execution is not a successful completed run")
    verification_structure = _resolve(fold_dir, verification.get("structure"),
                                      "verification structure path")
    if verification_structure != structure_file:
        _fail("Verification and report identify different structures")

    residues, structure_lengths = _read_ca_residues(
        structure_file, submitted_order, submitted_sequences
    )
    if verification.get("lengths") != structure_lengths:
        _fail("Verification chain lengths do not match validated structure lengths")

    pae = _load_npz_array(paths["pae"], "pae")
    plddt = _load_npz_array(paths["plddt"], "plddt")
    residue_count = len(residues)
    if pae.ndim != 2 or pae.shape != (residue_count, residue_count):
        _fail(f"PAE shape {pae.shape} does not match ({residue_count}, {residue_count})")
    if plddt.ndim != 1 or plddt.shape != (residue_count,):
        _fail(f"pLDDT shape {plddt.shape} does not match ({residue_count},)")
    if not np.all(np.isfinite(pae)) or np.any(pae < 0):
        _fail("PAE contains non-finite or negative values")
    if not np.all(np.isfinite(plddt)) or np.any(plddt < 0) or np.any(plddt > 1):
        _fail("Boltz pLDDT must contain finite normalized values between 0 and 1")
    if list(pae.shape) != fold.get("pae_shape") or list(pae.shape) != verification.get("pae_shape"):
        _fail("Declared PAE shape does not match the source array")
    if residue_count != fold.get("plddt_values") or residue_count != verification.get("plddt_values"):
        _fail("Declared pLDDT value count does not match the source array")

    for residue, normalized_plddt in zip(residues, plddt, strict=True):
        value = float(normalized_plddt) * 100.0
        if not math.isclose(value, residue.pop("_cif_plddt"),
                            rel_tol=0.0, abs_tol=_PLDDT_CIF_TOLERANCE):
            _fail(f"CIF and NPZ pLDDT disagree at residue index {residue['index0']}")
        residue["plddt"] = value

    pair_scores, chain_ptm, pair_metrics = _validate_pair_metrics(confidence, submitted_order)
    if fold.get("pair_chains_iptm") != confidence.get("pair_chains_iptm"):
        _fail("Report and confidence pair_chains_iptm differ")
    if verification.get("pair_chains_iptm") != confidence.get("pair_chains_iptm"):
        _fail("Verification and confidence pair_chains_iptm differ")
    iptm = _score(confidence.get("iptm"), "confidence iptm")
    if iptm != _score(fold.get("iptm"), "report iptm"):
        _fail("Report and confidence ipTM differ")
    if iptm != _score(verification.get("iptm"), "verification iptm"):
        _fail("Verification and confidence ipTM differ")
    scalar_confidence: dict[str, Any] = {}
    for key, value in confidence.items():
        if key in {"pair_chains_iptm", "chains_ptm"}:
            continue
        scalar_confidence[key] = _finite_number(value, f"confidence {key}")

    sequence_hypotheses = _dict(report.get("sequence_hypotheses"), "sequence_hypotheses")
    biological_chains = _dict(sequence_hypotheses.get("chains"), "biological chain hypotheses")
    chains: list[dict[str, Any]] = []
    offset = 0
    for chain_index, submitted_chain in enumerate(submitted_order):
        candidate_chain = submitted_to_candidate[submitted_chain]
        original_chain = candidate_to_original[candidate_chain]
        biological = deepcopy(_dict(biological_chains.get(original_chain),
                                    f"biological chain {original_chain}"))
        sequence = submitted_sequences[submitted_chain]
        chain_plddt = plddt[offset:offset + len(sequence)].astype(np.float64) * 100.0
        chains.append({
            "chain_index": chain_index,
            "submitted_chain_id": submitted_chain,
            "candidate_chain_id": candidate_chain,
            "original_chain_id": original_chain,
            "length": len(sequence),
            "sequence": sequence,
            "sequence_sha256": hashlib.sha256(sequence.encode("ascii")).hexdigest(),
            "residue_start0": offset,
            "residue_end0_exclusive": offset + len(sequence),
            "plddt_statistics": _array_statistics(chain_plddt),
            "biological_context": biological,
        })
        for residue in residues[offset:offset + len(sequence)]:
            residue["candidate_chain_id"] = candidate_chain
            residue["original_chain_id"] = original_chain
        for pair in pair_metrics:
            if pair["row_submitted_chain_id"] == submitted_chain:
                pair["row_candidate_chain_id"] = candidate_chain
                pair["row_original_chain_id"] = original_chain
        offset += len(sequence)
    for pair in pair_metrics:
        column_chain = pair["column_submitted_chain_id"]
        candidate_chain = submitted_to_candidate[column_chain]
        pair["column_candidate_chain_id"] = candidate_chain
        pair["column_original_chain_id"] = candidate_to_original[candidate_chain]

    chain_blocks: list[dict[str, Any]] = []
    for row_chain in chains:
        row_start = row_chain["residue_start0"]
        row_end = row_chain["residue_end0_exclusive"]
        for column_chain in chains:
            column_start = column_chain["residue_start0"]
            column_end = column_chain["residue_end0_exclusive"]
            block = pae[row_start:row_end, column_start:column_end]
            chain_blocks.append({
                "row_submitted_chain_id": row_chain["submitted_chain_id"],
                "row_candidate_chain_id": row_chain["candidate_chain_id"],
                "row_original_chain_id": row_chain["original_chain_id"],
                "column_submitted_chain_id": column_chain["submitted_chain_id"],
                "column_candidate_chain_id": column_chain["candidate_chain_id"],
                "column_original_chain_id": column_chain["original_chain_id"],
                "row_start0": row_start,
                "row_end0_exclusive": row_end,
                "column_start0": column_start,
                "column_end0_exclusive": column_end,
                "shape": [int(block.shape[0]), int(block.shape[1])],
                "statistics": _array_statistics(block),
            })

    source_files = {
        role: {"path": str(path), "sha256": hashes[role]}
        for role, path in paths.items()
    }
    return {
        "artifact_type": "onkorag.public_complex_chain_aware",
        "schema_version": 1,
        "status": "validated_public_structural_hypothesis",
        "candidate_id": candidate_id,
        "patient_specific": False,
        "physical_binding_established": False,
        "clinical_benefit_established": False,
        "structure": {
            "format": "mmcif",
            "path": str(structure_file),
            "sha256": hashes["structure"],
            "model_index": 0,
            "coordinate_representation": "CA_only_in_this_artifact; full_atoms_remain_in_source_mmcif",
            "residue_count": residue_count,
            "chain_count": len(chains),
            "chain_id_namespace": "submitted_chain_id",
        },
        "chains": chains,
        "chain_mapping": {
            "submitted_chain_to_candidate_chain_ids": deepcopy(submitted_to_candidate),
            "candidate_chain_to_original_chain_ids": deepcopy(candidate_to_original),
        },
        "residues": residues,
        "confidence": {
            **scalar_confidence,
            "chains_ptm_by_submitted_chain": chain_ptm,
            "pair_chains_iptm_by_submitted_chain": pair_scores,
            "pair_metrics": pair_metrics,
            "chain_index_order": submitted_order,
        },
        "plddt": {
            "units": "0_to_100_model_confidence_scale",
            "source_values": "normalized_0_to_1_multiplied_by_100",
            "shape": [int(plddt.shape[0])],
            "dtype": str(plddt.dtype),
            "statistics": _array_statistics(plddt.astype(np.float64) * 100.0),
            "residue_records": "residues",
        },
        "pae": {
            "units": "angstrom",
            "shape": [int(pae.shape[0]), int(pae.shape[1])],
            "dtype": str(pae.dtype),
            "statistics": _array_statistics(pae),
            "chain_block_statistics": chain_blocks,
            "full_matrix_embedded": False,
            "full_matrix_source": "pae",
        },
        "validation": {
            "status": "all_checks_passed",
            "submitted_input_sha256": "matched_report_verification_and_execution",
            "candidate_input_sha256": "matched_report_content_sha256",
            "chain_sequences": "exact_match_after_declared_remapping_and_against_mmcif",
            "chain_lengths": "matched_submitted_input_mmcif_and_verification",
            "array_shapes": "matched_residue_count_report_and_verification",
            "plddt_mmcif_npz_absolute_tolerance": _PLDDT_CIF_TOLERANCE,
            "confidence_metrics": "iptm_and_pair_metrics_matched_report_verification_and_confidence",
        },
        "provenance": {
            "evidence_source": candidate.get("evidence_source"),
            "input_relation": fold.get("input_relation"),
            "method": fold.get("method"),
            "source_files": source_files,
        },
        "uncertainty": {
            "calibration_status": "uncalibrated_model_metrics",
            "plddt_interpretation": "Residue model confidence, not probability of correctness.",
            "pae_interpretation": "Predicted aligned error, not observed experimental error.",
            "iptm_interpretation": fold.get("interpretation"),
            "limitations": [
                "This is a public structural hypothesis, never a patient-specific result.",
                "Predicted interface metrics do not prove physical binding or clinical benefit.",
                "The artifact contains CA coordinates and PAE summaries; full atoms and the full PAE matrix remain in their hashed source files.",
            ],
        },
        "interpretation": (
            "Public KRAS G12D-RAF1 Boltz structural hypothesis with explicit submitted, "
            "candidate, and original biological chain identities. These predictions are not "
            "patient-specific, experimentally confirmed binding, or evidence of clinical benefit."
        ),
    }


def write_public_complex_artifact(
    report_path: str | os.PathLike[str],
    output_path: str | os.PathLike[str],
    *,
    candidate_id: str = "candidate_001",
) -> dict[str, Any]:
    """Validate all inputs, then atomically write the complete JSON artifact."""

    artifact = build_public_complex_artifact(report_path, candidate_id=candidate_id)
    destination = Path(output_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=destination.parent,
            prefix=destination.name + ".", suffix=".tmp", delete=False,
        ) as handle:
            temporary_name = handle.name
            json.dump(artifact, handle, indent=2, allow_nan=False)
            handle.write("\n")
        os.replace(temporary_name, destination)
    finally:
        if temporary_name is not None and os.path.exists(temporary_name):
            os.unlink(temporary_name)
    return artifact


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Path to the integrated public-complex report JSON")
    parser.add_argument("output", help="Destination chain-aware artifact JSON")
    parser.add_argument("--candidate-id", default="candidate_001")
    args = parser.parse_args(argv)
    artifact = write_public_complex_artifact(args.report, args.output, candidate_id=args.candidate_id)
    print(json.dumps({
        "output": str(Path(args.output).resolve()),
        "candidate_id": artifact["candidate_id"],
        "chain_count": artifact["structure"]["chain_count"],
        "residue_count": artifact["structure"]["residue_count"],
        "pae_shape": artifact["pae"]["shape"],
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
