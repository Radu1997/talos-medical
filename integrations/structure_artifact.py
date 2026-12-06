"""Build a structure artifact from the supplied protein evidence."""
import hashlib
import json
import re
from datetime import date

STANDARD_AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWY"
STRUCTURE_KINDS = ("reference", "mutant_prediction", "experimental")
CONTEXT_FIELDS = ("case_id", "target_id", "drug_id", "decision_date", "input_hash")


def _clean(value):
    return isinstance(value, str) and value != "" and value.strip() == value


def _context_ok(context):
    if not isinstance(context, dict):
        raise ValueError("context must be a dict")
    if set(context.keys()) != set(CONTEXT_FIELDS):
        raise ValueError("context keys do not match")
    for key in CONTEXT_FIELDS:
        if not _clean(context[key]):
            raise ValueError("context values must be clean strings")
    decision_date = context["decision_date"]
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", decision_date) is None:
        raise ValueError("decision_date must be YYYY-MM-DD")
    try:
        date.fromisoformat(decision_date)
    except ValueError:
        raise ValueError("decision_date is not a real date")
    if re.fullmatch(r"[0-9a-f]{64}", context["input_hash"]) is None:
        raise ValueError("input_hash must be 64 lowercase hex characters")
    return True


def _variant_ok(variant):
    if not isinstance(variant, dict):
        raise ValueError("variant must be a dict")
    for key in ("position", "reference", "alternate", "hgvs"):
        if key not in variant:
            raise ValueError("variant missing key")
    position = variant["position"]
    if isinstance(position, bool) or not isinstance(position, int) or position <= 0:
        raise ValueError("variant position must be a positive integer")
    reference = variant["reference"]
    alternate = variant["alternate"]
    for amino_acid in (reference, alternate):
        if not isinstance(amino_acid, str) or len(amino_acid) != 1 or amino_acid not in STANDARD_AMINO_ACIDS:
            raise ValueError("variant amino acids must be uppercase standard residues")
    if reference == alternate:
        raise ValueError("reference and alternate must differ")
    hgvs = variant["hgvs"]
    if not _clean(hgvs) or not hgvs.startswith("p."):
        raise ValueError("hgvs must be a clean p.-style string")
    return True


def _subject_ok(subject, context):
    if not isinstance(subject, dict):
        raise ValueError("subject must be a dict")
    for key in ("case_id", "gene", "drug_id", "variant"):
        if key not in subject:
            raise ValueError("subject missing key")
    if subject["case_id"] != context["case_id"]:
        raise ValueError("subject case_id does not match context")
    gene = subject["gene"]
    if not _clean(gene) or gene != context["target_id"]:
        raise ValueError("subject gene must be clean and match context target_id")
    if subject["drug_id"] != context["drug_id"]:
        raise ValueError("subject drug_id does not match context")
    _variant_ok(subject["variant"])
    return True


def _residues_ok(residues):
    if not isinstance(residues, list) or len(residues) == 0:
        raise ValueError("residues must be a non-empty list")
    seen = []
    for row in residues:
        if not isinstance(row, dict):
            raise ValueError("residue row must be a dict")
        for key in ("residue", "amino_acid", "three_letter", "plddt"):
            if key not in row:
                raise ValueError("residue row missing key")
        residue = row["residue"]
        if isinstance(residue, bool) or not isinstance(residue, int) or residue <= 0:
            raise ValueError("residue number must be a positive integer")
        if residue in seen:
            raise ValueError("duplicate residue number")
        seen.append(residue)
        amino_acid = row["amino_acid"]
        if not isinstance(amino_acid, str) or len(amino_acid) != 1 or amino_acid not in STANDARD_AMINO_ACIDS:
            raise ValueError("residue amino_acid must be uppercase standard")
        three_letter = row["three_letter"]
        if not _clean(three_letter) or three_letter != three_letter.upper():
            raise ValueError("residue three_letter must be uppercase")
        plddt = row["plddt"]
        if isinstance(plddt, bool) or not isinstance(plddt, (int, float)):
            raise ValueError("residue plddt must be int or float")
        if plddt < 0 or plddt > 100 or plddt != plddt:
            raise ValueError("residue plddt must be finite and between 0 and 100")
    return True


def _structure_ok(structure, subject):
    if not isinstance(structure, dict):
        raise ValueError("structure must be a dict")
    for key in ("gene", "assembly", "transcript_id", "sequence", "structure_path", "structure_kind", "model_version", "structure_sha256", "residues"):
        if key not in structure:
            raise ValueError("structure missing key")
    if structure["gene"] != subject["gene"]:
        raise ValueError("structure gene does not match subject")
    assembly = structure["assembly"]
    if assembly not in ("GRCh37", "GRCh38"):
        raise ValueError("assembly must be GRCh37 or GRCh38")
    if not _clean(structure["transcript_id"]):
        raise ValueError("transcript_id must be clean")
    sequence = structure["sequence"]
    if not isinstance(sequence, str) or sequence == "" or sequence != sequence.upper():
        raise ValueError("sequence must be non-empty uppercase")
    for ch in sequence:
        if ch not in STANDARD_AMINO_ACIDS:
            raise ValueError("sequence contains a non-standard amino acid")
    if not _clean(structure["structure_path"]):
        raise ValueError("structure_path must be clean")
    if structure["structure_kind"] not in STRUCTURE_KINDS:
        raise ValueError("structure_kind is not supported")
    if not _clean(structure["model_version"]):
        raise ValueError("model_version must be clean")
    sha = structure["structure_sha256"]
    if not isinstance(sha, str) or re.fullmatch(r"[0-9a-f]{64}", sha) is None:
        raise ValueError("structure_sha256 must be 64 lowercase hex characters")
    _residues_ok(structure["residues"])
    return True


def build_structure_artifact(subject, structure, context):
    _context_ok(context)
    _subject_ok(subject, context)
    _structure_ok(structure, subject)

    variant = subject["variant"]
    position = variant["position"]
    sequence = structure["sequence"]
    if position > len(sequence):
        raise ValueError("variant position is outside the protein sequence")

    matches = []
    for row in structure["residues"]:
        if row["residue"] == position:
            matches.append(row)
    if len(matches) != 1:
        raise ValueError("residue map must contain exactly one matching residue")
    match_row = matches[0]
    if match_row["amino_acid"] != variant["reference"]:
        raise ValueError("residue amino acid does not match reference")
    if sequence[position - 1] != variant["reference"]:
        raise ValueError("sequence residue does not match reference")

    residue_row = {}
    residue_row["residue"] = position
    residue_row["reference"] = variant["reference"]
    residue_row["alternate"] = variant["alternate"]
    residue_row["structure_residue"] = position
    residue_row["structure_amino_acid"] = variant["reference"]
    residue_row["structure_three_letter"] = match_row["three_letter"]
    residue_row["plddt"] = match_row["plddt"]
    residue_row["coverage"] = "verified_in_model"

    variant_out = {}
    variant_out["position"] = position
    variant_out["reference"] = variant["reference"]
    variant_out["alternate"] = variant["alternate"]
    variant_out["hgvs"] = variant["hgvs"]
    variant_out["gene"] = subject["gene"]

    caveats = [
        "This is a computational reference model, not experimental evidence.",
        "No binding, exposure, efficacy or clinical benefit is established."
    ]
    structure_confidence = {}
    structure_confidence["model"] = structure["model_version"]
    structure_confidence["plddt_at_variant_site"] = match_row["plddt"]
    structure_confidence["residue_count"] = len(structure["residues"])
    structure_confidence["source"] = "computational_reference_model"
    uncertainty = {}
    uncertainty["calibration"] = "uncalibrated"
    uncertainty["structure_confidence"] = structure_confidence
    uncertainty["caveats"] = caveats

    context_copy = dict(context)

    payload = {}
    payload["population"] = "breast"
    payload["provenance"] = "structure:" + structure["transcript_id"] + "|" + structure["model_version"] + "|" + structure["structure_sha256"]
    payload["context"] = context_copy
    payload["case_id"] = context["case_id"]
    payload["evidence_refs"] = [context["case_id"] + "|" + subject["gene"] + "|" + variant["hgvs"]]
    payload["assembly"] = structure["assembly"]
    payload["transcript_id"] = structure["transcript_id"]
    payload["protein_sequence"] = sequence
    payload["residue_map"] = [residue_row]
    payload["structure_path"] = structure["structure_path"]
    payload["structure_kind"] = structure["structure_kind"]
    payload["structure_sha256"] = structure["structure_sha256"]
    payload["model_version"] = structure["model_version"]
    payload["target_id"] = context["target_id"]
    payload["drug_id"] = context["drug_id"]
    payload["variant"] = variant_out
    payload["patient_specific"] = False
    payload["clinical_release"] = False
    payload["uncertainty"] = uncertainty
    return payload
