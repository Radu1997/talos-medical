"""Reference-based synthetic DNA windows and explicitly synthetic FHIR derivatives.

AlphaGenome is a variant-effect predictor, not a DNA generator.  This module builds
local reference/alternate sequence windows; network prediction lives in the runner.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping

from onkorag.integrations.snv_contract import normalize_snv


WIDTH = 16384
_CHROMOSOMES = {str(index) for index in range(1, 23)} | {"X", "Y"}


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def variant_identity(variant: Mapping[str, object]) -> str:
    fields = [variant.get(key) for key in ("assembly", "chromosome", "position", "ref", "alt")]
    payload = json.dumps(fields, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def normalize_variant(resource: Mapping[str, object], allele: Mapping[str, object]) -> dict:
    """Normalize a FHIR SNV or simple deletion/insertion without guessing coordinates."""
    if not isinstance(resource, Mapping) or not isinstance(allele, Mapping):
        raise ValueError("MolecularSequence and variant must be objects")
    ref = allele.get("referenceAllele")
    alt = allele.get("observedAllele")
    if ref is None or alt is None:
        raise ValueError("Variant alleles are missing")
    if not isinstance(ref, str) or not isinstance(alt, str):
        raise ValueError("Variant alleles must be strings")
    ref, alt = ref.upper(), alt.upper()
    if re.fullmatch(r"[ACGT]", ref or "") and re.fullmatch(r"[ACGT]", alt or ""):
        return normalize_snv({**resource, "variant": [{**allele, "referenceAllele": ref, "observedAllele": alt}]})
    if not re.fullmatch(r"[ACGT]*", ref) or not re.fullmatch(r"[ACGT]*", alt):
        raise ValueError("Only uppercase ACGT alleles are supported")
    if not ref and not alt:
        raise ValueError("At least one allele must be nonempty")
    if ref and alt:
        raise ValueError("Only SNVs, deletions and insertions are supported")
    reference = resource.get("referenceSeq")
    if not isinstance(reference, Mapping):
        raise ValueError("referenceSeq is required")
    build = reference.get("genomeBuild")
    if build not in ("GRCh37", "GRCh37/hg19", "GRCh38", "GRCh38/hg38"):
        raise ValueError("Unsupported genome assembly")
    assembly = "GRCh37" if str(build).startswith("GRCh37") else "GRCh38"
    chromosome = reference.get("chromosome", {}).get("text", "") if isinstance(reference.get("chromosome"), Mapping) else ""
    chromosome = str(chromosome).removeprefix("chr").upper()
    if chromosome not in _CHROMOSOMES:
        raise ValueError("Unsupported chromosome")
    if resource.get("coordinateSystem") != 0:
        raise ValueError("Only zero-based half-open indel coordinates are supported")
    start, end = allele.get("start"), allele.get("end")
    if type(start) is not int or type(end) is not int or start < 0:
        raise ValueError("Invalid indel coordinates")
    if ref and end - start != len(ref):
        raise ValueError("Deletion span does not match REF")
    if alt and end != start:
        raise ValueError("Insertion must have an empty reference interval")
    return {"assembly": assembly, "chromosome": chromosome, "position": start + 1,
            "ref": ref, "alt": alt, "end_inferred": False}


def gene_symbol(resource: Mapping[str, object]) -> str:
    values = [extension.get("valueString") for extension in resource.get("extension", [])
              if isinstance(extension, Mapping) and extension.get("url") == "urn:onkorag:gene"]
    values = [value.strip() for value in values if isinstance(value, str) and value.strip()]
    if len(values) != 1 or not re.fullmatch(r"[A-Z0-9][A-Z0-9.-]{0,63}", values[0]):
        raise ValueError("Exactly one valid gene symbol is required")
    return values[0]


def window_start(variant: Mapping[str, object], width: int = WIDTH) -> int:
    if type(width) is not int or width != WIDTH:
        raise ValueError("Only the verified 16384 bp window is supported")
    position = variant.get("position")
    if type(position) is not int or position < 1:
        raise ValueError("Variant position must be positive")
    start = position - 1 - width // 2
    if start < 0:
        raise ValueError("Insufficient genomic flank for a centered window")
    return start


def make_alternate_window(reference: str, variant: Mapping[str, object], start0: int) -> str:
    if not isinstance(reference, str) or len(reference) != WIDTH or not re.fullmatch(r"[ACGT]+", reference):
        raise ValueError("Reference window must contain exactly 16384 uppercase ACGT bases")
    offset = variant["position"] - 1 - start0
    ref, alt = variant.get("ref"), variant.get("alt")
    if not isinstance(ref, str) or not isinstance(alt, str):
        raise ValueError("Variant alleles are invalid")
    if reference[offset:offset + len(ref)] != ref:
        raise ValueError("REF does not match the retrieved reference window")
    alternate = reference[:offset] + alt + reference[offset + len(ref):]
    if not alternate or not re.fullmatch(r"[ACGT]+", alternate):
        raise ValueError("Alternate window is invalid")
    return alternate


def fasta(records: list[tuple[str, str]]) -> str:
    lines = []
    for name, sequence in records:
        if not re.fullmatch(r"[A-Za-z0-9_.|-]+", name) or not isinstance(sequence, str):
            raise ValueError("Invalid FASTA record")
        lines.append(">" + name)
        lines.extend(sequence[offset:offset + 80] for offset in range(0, len(sequence), 80))
    return "\n".join(lines) + "\n"


def _resource_url(resource_id: str) -> str:
    import uuid
    return "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "onkorag:synthetic-dna:" + resource_id))


def _entry(resource: dict) -> dict:
    return {"fullUrl": _resource_url(resource["id"]), "resource": resource}


def build_patient_bundle(case_id: str, patient_reference: str, results: list[dict]) -> dict:
    """Build a separate derivative bundle; never overwrite source patient facts."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", case_id):
        raise ValueError("Invalid case ID")
    specimen_id = "synthetic-specimen-" + hashlib.sha256(case_id.encode()).hexdigest()[:20]
    specimen = {
        "resourceType": "Specimen", "id": specimen_id, "status": "available",
        "meta": {"tag": [{"system": "urn:onkorag:data-status", "code": "synthetic-not-observed"}]},
        "type": {"text": "Synthetic tumor-derived DNA/RNA research specimen"},
        "subject": {"reference": patient_reference},
        "note": [{"text": "Computationally derived synthetic specimen; no physical biospecimen exists."}],
    }
    entries = [_entry(specimen)]
    for result in results:
        variant = result["variant"]
        key = variant_identity(variant)
        sequence_id = "synthetic-dna-" + key
        sequence = {
            "resourceType": "MolecularSequence", "id": sequence_id, "type": "dna", "coordinateSystem": 0,
            "meta": {"tag": [{"system": "urn:onkorag:data-status", "code": "synthetic-reference-derived"}]},
            "patient": {"reference": patient_reference},
            "specimen": {"reference": _resource_url(specimen_id)},
            "referenceSeq": {
                "genomeBuild": variant["assembly"], "chromosome": {"text": "chr" + variant["chromosome"]},
                "windowStart": result["window_start0"], "windowEnd": result["window_start0"] + WIDTH,
                "referenceSeqString": result["reference"],
            },
            "observedSeq": result["alternate"],
            "variant": [{
                "start": variant["position"] - 1,
                "end": variant["position"] - 1 + len(variant["ref"]),
                "referenceAllele": variant["ref"], "observedAllele": variant["alt"],
            }],
            "extension": [
                {"url": "urn:onkorag:gene", "valueString": result["gene"]},
                {"url": "urn:onkorag:synthetic", "valueBoolean": True},
            ],
        }
        entries.append(_entry(sequence))
        annotation = result.get("alphagenome")
        if isinstance(annotation, Mapping) and annotation.get("status") == "completed":
            prediction = annotation["regulatory_prediction"]
            if isinstance(prediction.get("mean_absolute_track_difference"), (int, float)):
                effect = prediction["mean_absolute_track_difference"]
            else:
                scores = [abs(track["raw_score"]) for track in prediction.get("tracks", [])
                          if isinstance(track.get("raw_score"), (int, float))]
                effect = sum(scores) / len(scores) if scores else None
            observation = {
                "resourceType": "Observation", "id": "predicted-rna-" + key, "status": "final",
                "meta": {"tag": [{"system": "urn:onkorag:data-status", "code": "model-predicted-not-measured"}]},
                "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "laboratory"}]}],
                "code": {"text": "AlphaGenome predicted mean absolute RNA-track difference"},
                "subject": {"reference": patient_reference},
                "specimen": {"reference": _resource_url(specimen_id)},
                "derivedFrom": [{"reference": _resource_url(sequence_id)}],
                "method": {"text": "AlphaGenome variant-effect prediction"},
                "component": [{"code": {"text": "Prediction interval length"},
                               "valueInteger": prediction["interval_length"]}],
                "note": [{"text": "Synthetic model output; not a measured RNA biomarker or clinical result."}],
            }
            if effect is not None:
                observation["valueQuantity"] = {"value": effect,
                                                "unit": "mean absolute predicted RNA-track difference"}
            entries.append(_entry(observation))
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}
