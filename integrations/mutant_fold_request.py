"""Build a strictly scoped single-substitution Boltz input from a mapped variant."""

from __future__ import annotations

import hashlib
from typing import Any


_STANDARD_AMINO_ACIDS = frozenset("ACDEFGHIKLMNPQRSTVWY")


def _sequence_sha256(sequence: str) -> str:
    return hashlib.sha256(sequence.encode("utf-8")).hexdigest()


def build_mutant_fold_request(mapping: dict[str, Any]) -> dict[str, Any]:
    """Prepare an exact one-residue mutant monomer request for Boltz."""

    if not isinstance(mapping, dict):
        raise ValueError("mapping must be a dictionary")
    sequence_only = mapping.get("status") == "mapped_reference_sequence"
    if mapping.get("status") not in ("mapped_reference_structure", "mapped_reference_sequence"):
        raise ValueError("variant must be mapped to a reference structure")
    expected_kind = "canonical_reference_sequence" if sequence_only else "canonical_reference_prediction"
    if mapping.get("structure_kind") != expected_kind:
        raise ValueError("only canonical reference predictions are supported")
    if sequence_only and mapping.get("sequence_verified") is not True:
        raise ValueError("canonical sequence identity must be verified")
    if mapping.get("patient_specific") is not False:
        raise ValueError("the source structure must not be patient-specific")

    identity_keys = ("gene", "transcript_id", "protein_id", "uniprot")
    identities: dict[str, str] = {}
    for key in identity_keys:
        value = mapping.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"missing required provenance identity: {key}")
        identities[key] = value

    reference = mapping.get("reference_protein")
    if (
        not isinstance(reference, str)
        or not 20 <= len(reference) <= 5000
        or any(amino_acid not in _STANDARD_AMINO_ACIDS for amino_acid in reference)
    ):
        raise ValueError("reference protein must be 20-5000 standard uppercase amino acids")

    residue = mapping.get("residue")
    if isinstance(residue, bool) or not isinstance(residue, int) or residue < 1:
        raise ValueError("residue must be a positive integer")
    if residue > len(reference):
        raise ValueError("residue lies outside the reference protein")

    amino_acids = mapping.get("amino_acids")
    if not isinstance(amino_acids, str) or len(amino_acids) != 3 or amino_acids[1] != "/":
        raise ValueError("amino_acids must be an exact X/Y substitution")
    reference_amino_acid, alternate_amino_acid = amino_acids[0], amino_acids[2]
    if (
        reference_amino_acid not in _STANDARD_AMINO_ACIDS
        or alternate_amino_acid not in _STANDARD_AMINO_ACIDS
        or reference_amino_acid == alternate_amino_acid
    ):
        raise ValueError("amino_acids must be a non-synonymous standard substitution")
    if reference[residue - 1] != reference_amino_acid:
        raise ValueError("substitution reference residue does not match the protein sequence")

    coordinates = [] if sequence_only else mapping.get("coordinates")
    if not sequence_only and (not isinstance(coordinates, list) or not coordinates):
        raise ValueError("reference coordinates are required")
    matching_coordinate_count = 0
    for coordinate in coordinates:
        if not isinstance(coordinate, dict):
            raise ValueError("coordinate rows must be dictionaries")
        coordinate_residue = coordinate.get("residue")
        if isinstance(coordinate_residue, bool) or not isinstance(coordinate_residue, int):
            raise ValueError("coordinate residues must be integers")
        if coordinate_residue == residue:
            if coordinate.get("amino_acid") != reference_amino_acid:
                raise ValueError("mapped coordinate does not match the substitution reference")
            matching_coordinate_count += 1
    if not sequence_only and matching_coordinate_count != 1:
        raise ValueError("exactly one matching coordinate is required at the substituted residue")

    mutant = reference[: residue - 1] + alternate_amino_acid + reference[residue:]
    differences = [index for index, pair in enumerate(zip(reference, mutant)) if pair[0] != pair[1]]
    if len(mutant) != len(reference) or differences != [residue - 1]:
        raise ValueError("mutant construction did not produce exactly one substitution")

    return {
        "status": "mutant_fold_prepared",
        "structure_kind": "single_variant_mutant_prediction",
        "patient_specific": False,
        "complete_patient_haplotype": False,
        "phase_status": "unknown_not_selected",
        "protein_sequence": mutant,
        "mutation": {
            "residue": residue,
            "reference": reference_amino_acid,
            "alternate": alternate_amino_acid,
            "label": f"{reference_amino_acid}{residue}{alternate_amino_acid}",
        },
        "provenance": {
            "gene": identities["gene"],
            "transcript": identities["transcript_id"],
            "protein_id": identities["protein_id"],
            "uniprot": identities["uniprot"],
            "reference_sequence_sha256": _sequence_sha256(reference),
            "mutant_sequence_sha256": _sequence_sha256(mutant),
        },
        "boltz_payload": {
            "version": 1,
            "sequences": [
                {"protein": {"id": "A", "sequence": mutant, "msa": "empty"}}
            ],
        },
        "limitations": (
            "Models one selected SNV on the canonical reference sequence only; other variants, "
            "phase, isoform expression, and the complete patient haplotype are unknown."
        ),
    }
