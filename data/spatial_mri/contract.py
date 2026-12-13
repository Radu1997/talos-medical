"""Fail-closed data, provenance and immutability contracts for spatial MRI.

The validators in this module establish software eligibility only. They cannot
prove biological identity, assay quality or registration accuracy.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re

SCHEMA_VERSION = "talos.spatial-mri.data.v1"
ORIGINS = {"measured", "predicted", "synthetic", "reference_transfer"}
SPLITS = {"train", "validation", "test"}


class ContractError(ValueError):
    """A machine-readable contract rejection."""

    def __init__(self, reason: str, detail: str | None = None):
        self.reason = str(reason)
        super().__init__(self.reason if detail is None else f"{self.reason}: {detail}")


def _mapping(value, name="record"):
    if not isinstance(value, dict):
        raise ContractError("invalid_" + name)
    return value


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ContractError("missing_" + field)
    return value.strip()


def _boolean(value):
    return value if value in (True, False, None) else "unknown"


def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_json(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _without_hash(manifest):
    return {key: value for key, value in manifest.items() if key != "manifest_sha256"}


def validate_variant(record, *, expected_reference=None):
    """Validate one independently established, decomposed transcript variant."""
    record = _mapping(record, "variant")
    assembly = _text(record.get("assembly"), "assembly")
    if assembly not in {"GRCh37", "GRCh38"}:
        raise ContractError("wrong_assembly")
    convention = _text(record.get("coordinate_convention"), "coordinate_convention")
    if convention not in {"1_based", "1-based"}:
        raise ContractError("mixed_coordinate_conventions")
    chromosome = _text(record.get("chromosome"), "chromosome").upper().removeprefix("CHR")
    if chromosome not in {str(index) for index in range(1, 23)} | {"X", "Y", "MT"}:
        raise ContractError("invalid_chromosome")
    position = record.get("position")
    if isinstance(position, bool) or not isinstance(position, int) or position < 1:
        raise ContractError("invalid_position")
    ref = _text(record.get("ref"), "ref").upper()
    alt = _text(record.get("alt"), "alt").upper()
    if not re.fullmatch(r"[ACGT]+", ref) or not re.fullmatch(r"[ACGT]+", alt) or ref == alt:
        raise ContractError("invalid_alleles")
    if "," in _text(record.get("alt"), "alt"):
        raise ContractError("multiallelic_not_decomposed")
    variant_id = _text(record.get("variant_id"), "variant_id")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", variant_id):
        raise ContractError("invalid_variant_id")
    reference_digest = _text(record.get("reference_digest"), "reference_digest").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", reference_digest):
        raise ContractError("invalid_reference_digest")
    transcript = _text(record.get("transcript_accession"), "transcript_accession")
    accession, separator, version = transcript.partition(".")
    if not accession or not separator or not version.isdigit():
        raise ContractError("transcript_version_required")
    strand = record.get("strand")
    if strand not in {"+", "-"}:
        raise ContractError("invalid_strand")
    consequence = _text(record.get("consequence"), "consequence")
    normalized = {
        **copy.deepcopy(record), "assembly": assembly, "coordinate_convention": "1_based",
        "chromosome": chromosome, "position": position, "ref": ref, "alt": alt,
        "variant_id": variant_id, "reference_digest": reference_digest,
        "transcript_accession": transcript, "strand": strand, "consequence": consequence,
    }
    if expected_reference is not None:
        expected_reference = _mapping(expected_reference, "reference")
        if expected_reference.get("assembly") not in (None, assembly):
            raise ContractError("wrong_assembly")
        for field in ("chromosome", "position", "ref"):
            if field in expected_reference and expected_reference[field] != normalized[field]:
                raise ContractError("ref_mismatch" if field == "ref" else "reference_locus_mismatch")
    return normalized


def classify_assay(assay):
    """Separate total-gene capability from allele-informative measurement."""
    assay = _mapping(assay, "assay")
    origin = _text(assay.get("origin"), "origin")
    if origin not in ORIGINS:
        raise ContractError("invalid_origin")
    eligible = []
    reasons = {}
    counts = assay.get("gene_counts")
    if (isinstance(counts, dict) and counts and assay.get("count_units")
            and assay.get("gene_axis") and assay.get("count_provenance")):
        eligible.append("gene_expression")
    else:
        reasons["gene_expression"] = "missing_gene_counts"
    readout = assay.get("allele_readout", "total_gene")
    if readout == "raw_reads":
        missing = [name for name in ("raw_reads_available", "barcodes_available", "transcript_capture")
                   if assay.get(name) is not True]
        if not missing and assay.get("allele_mapping_qc") is True:
            eligible.append("rna_alt_fraction")
        else:
            reasons["rna_alt_fraction"] = "raw_reads_unavailable" if missing else "assay_not_allele_capable"
    elif readout == "validated_allele_specific_probe":
        if assay.get("probe_validation") is True and assay.get("transcript_capture") is True:
            eligible.append("rna_alt_fraction")
        else:
            reasons["rna_alt_fraction"] = "assay_not_allele_capable"
    else:
        reasons["rna_alt_fraction"] = "assay_not_allele_capable"
    return {
        "schema_version": SCHEMA_VERSION, "origin": origin,
        "eligible_tasks": eligible, "reasons": reasons,
        "allele_capable": "rna_alt_fraction" in eligible,
        "clinical_release": False,
    }


def allele_observation_status(observation, assay):
    """Return distinct missing-gene, capture, raw-read and coverage states."""
    observation = _mapping(observation, "allele_observation")
    capability = classify_assay(assay)
    if observation.get("gene") not in (assay.get("gene_counts") or {}):
        return {"status": "unavailable", "reason": "missing_gene", "estimate": None}
    if observation.get("within_captured_transcript") is not True:
        return {"status": "unavailable", "reason": "outside_captured_transcript", "estimate": None}
    if assay.get("allele_readout") == "raw_reads" and assay.get("raw_reads_available") is not True:
        return {"status": "unavailable", "reason": "raw_reads_unavailable", "estimate": None}
    if not capability["allele_capable"]:
        return {"status": "unavailable", "reason": "assay_not_allele_capable", "estimate": None}
    alt, ref = observation.get("alt"), observation.get("ref")
    if (isinstance(alt, bool) or isinstance(ref, bool) or not isinstance(alt, int)
            or not isinstance(ref, int) or alt < 0 or ref < 0):
        raise ContractError("invalid_allele_counts")
    if alt + ref == 0:
        return {"status": "unavailable", "reason": "no_allele_coverage", "estimate": None}
    return {"status": "available", "reason": None, "alt": alt, "ref": ref, "eligible_molecules": alt + ref}


def evaluate_eligibility(link, assay, *, task="registered_measurement"):
    """Evaluate one join without converting missing evidence into zero values."""
    link = _mapping(link, "link")
    if task not in {"registered_measurement", "conditional_inference", "gene_expression", "simulation"}:
        raise ContractError("unsupported_task")
    reasons = []
    checks = (
        ("same_patient", "patient_mismatch"), ("same_lesion", "lesion_mismatch"),
        ("same_specimen", "specimen_mismatch"), ("side_match", "side_mismatch"),
        ("temporal_compatibility", "time_mismatch"), ("registered", "unregistered"),
    )
    for field, reason in checks:
        if link.get(field) is not True:
            reasons.append(reason if link.get(field) is False else "unknown_" + field)
    origins = link.get("origins")
    if not isinstance(origins, dict):
        reasons.append("missing_modality_origin")
        origins = {}
    required_origins = {"mri", "spatial_assay", "variant"}
    if set(origins) != required_origins or any(value not in ORIGINS for value in origins.values()):
        reasons.append("missing_modality_origin")
    elif task != "simulation" and any(origins[name] != "measured" for name in required_origins):
        reasons.append("provenance_mismatch")
    elif task == "simulation" and any(origins[name] != "synthetic" for name in required_origins):
        reasons.append("simulation_origin_required")
    if link.get("rights_established") is not True:
        reasons.append("rights_not_established")
    capability = classify_assay(assay)
    required_capability = "gene_expression" if task == "gene_expression" else "rna_alt_fraction"
    if required_capability not in capability["eligible_tasks"]:
        reasons.append(capability["reasons"].get(required_capability, "assay_not_allele_capable"))
    reasons = list(dict.fromkeys(reasons))
    if task != "simulation" and any(link.get(field) is True for field in ("synthetic", "synthetic_person")):
        reasons.append("provenance_mismatch")
    if task != "simulation" and link.get("observed") is False:
        reasons.append("provenance_mismatch")
    for field in ("patient_id", "lesion_id", "specimen_id", "series_id"):
        if not isinstance(link.get(field), str) or not link.get(field).strip():
            reasons.append("missing_" + field)
    if not isinstance(link.get("evidence_pointers"), dict) or not link["evidence_pointers"]:
        reasons.append("missing_evidence_pointers")
    reasons = list(dict.fromkeys(reasons))
    return {
        "schema_version": SCHEMA_VERSION, "task": task,
        "patient_id": link.get("patient_id"), "lesion_id": link.get("lesion_id"),
        "specimen_id": link.get("specimen_id"), "series_id": link.get("series_id"),
        "eligible_tasks": [] if reasons else [task],
        "measurement_status": "unavailable" if reasons else "available",
        "prediction_status": "not_run", "validation_status": "blocked" if reasons else "not_run",
        "reasons": reasons, "origins": copy.deepcopy(origins),
        "evidence_pointers": copy.deepcopy(link.get("evidence_pointers", {})),
        "clinical_release": False,
    }


def validate_source(record):
    """Validate source identity, integrity and explicit permitted uses."""
    record = _mapping(record, "source")
    source = {
        **copy.deepcopy(record),
        "source_id": _text(record.get("source_id"), "source_id"),
        "modality": _text(record.get("modality"), "modality"),
        "origin": _text(record.get("origin"), "origin"),
        "source_url": _text(record.get("source_url"), "source_url"),
        "license": _text(record.get("license"), "license"),
        "availability": _text(record.get("availability"), "availability"),
    }
    if source["origin"] not in ORIGINS:
        raise ContractError("invalid_origin")
    if (source["origin"] == "measured"
            and (record.get("synthetic") is True or record.get("synthetic_person") is True
                 or record.get("observed") is False or record.get("patient_data_used") is False)):
        raise ContractError("provenance_mismatch")
    digest = _text(record.get("sha256"), "sha256").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ContractError("invalid_source_hash")
    source["sha256"] = digest
    uses = record.get("permitted_uses")
    if not isinstance(uses, list) or not uses or not all(isinstance(use, str) and use for use in uses):
        raise ContractError("rights_not_established")
    source["permitted_uses"] = sorted(set(uses))
    source["training_permitted"] = "training" in source["permitted_uses"]
    source["clinical_release"] = False
    return source


def verify_source_file(record, path):
    """Verify local bytes without treating a declared checksum as verification."""
    source = validate_source(record)
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if digest != source["sha256"]:
        raise ContractError("source_hash_mismatch")
    return {"source_id": source["source_id"], "sha256": digest, "verified": True}


def freeze_manifest(manifest):
    """Return an immutable, hash-sealed manifest; no filesystem side effects."""
    manifest = copy.deepcopy(_mapping(manifest, "manifest"))
    manifest.pop("manifest_sha256", None)
    manifest.update({"schema_version": SCHEMA_VERSION, "frozen": True, "clinical_release": False})
    manifest["manifest_sha256"] = sha256_json(manifest)
    return manifest


def verify_frozen_manifest(manifest):
    manifest = _mapping(manifest, "manifest")
    if manifest.get("frozen") is not True or manifest.get("clinical_release") is not False:
        raise ContractError("manifest_not_frozen")
    digest = manifest.get("manifest_sha256")
    if not isinstance(digest, str) or digest != sha256_json(_without_hash(manifest)):
        raise ContractError("manifest_hash_mismatch")
    return True


def write_frozen_manifest(path, manifest):
    """Atomically freeze once; changing an existing frozen manifest is forbidden."""
    path = Path(path)
    frozen = freeze_manifest(manifest)
    encoded = json.dumps(frozen, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        verify_frozen_manifest(existing)
        if canonical_json(existing) != canonical_json(frozen):
            raise ContractError("manifest_frozen")
        return existing
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary.write_text(encoded, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return frozen


def dependency_is_current(artifact, manifest):
    verify_frozen_manifest(manifest)
    dependencies = _mapping(artifact, "artifact").get("dependency_hashes", {})
    return dependencies.get("data_manifest") == manifest["manifest_sha256"]
