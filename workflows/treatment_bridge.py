"""Associate retrospective treatment evidence with verified, simulated tissue volumes."""

import hashlib
import json
import math
import re
from collections import defaultdict

from onkorag.integrations.ddi import reversible_inhibition
from onkorag.integrations.toxicity import normal_tissue_margin


KINDS = ("rna_response", "interaction", "toxicity")
REQUIREMENTS = {
    "rna_response": "control-linked measured RNA change or a frozen, decoded CellGemma response",
    "interaction": "named co-exposure, enzyme, unbound exposure and inhibition assay",
    "toxicity": "paired target and off-target assays in declared tissue contexts",
}


def _text(data, key):
    value = data.get(key)
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{key} must be a nonempty string without surrounding whitespace")
    return value


def _digest(data, key):
    value = _text(data, key)
    if not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError(f"{key} must be a lowercase SHA-256 digest")
    return value


def _number(data, key):
    value = data.get(key)
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{key} must be a finite number")
    return float(value)


def _result(kind, data, intervention):
    """Keep empirical values and deterministic calculations distinguishable."""
    if kind == "rna_response":
        origin = _text(data, "origin")
        if origin not in ("measured", "cellgemma"):
            raise ValueError("RNA origin must identify a measurement or CellGemma")
        unit = _text(data, "unit")
        if unit not in ("log1p_difference", "log2_fold_change"):
            raise ValueError("Specify the expression change scale")
        result = {k: _text(data, k) for k in ("gene", "assay", "control_ref", "timepoint")}
        result.update(value=_number(data, "value"), unit=unit, origin=origin)
        if origin == "cellgemma":
            result.update({k: _digest(data, k) for k in (
                "model_sha256", "decoder_sha256", "prior_sha256", "gene_axis_sha256"
            )})
        return "measured" if origin == "measured" else "modeled", result
    if kind == "interaction":
        partner = _text(data, "partner")
        if partner.casefold() == intervention.casefold():
            raise ValueError("The partner must differ from the index intervention")
        enzyme = _text(data, "enzyme")
        cmax = _number(data, "unbound_cmax_uM")
        ki = _number(data, "ki_uM")
        calculation = reversible_inhibition(cmax, ki)
        result = {"partner": partner, "enzyme": enzyme, "unbound_cmax_uM": cmax, "ki_uM": ki,
                  "method": calculation["method"], "R": calculation["R"], "unit": "dimensionless"}
    else:
        target = _number(data, "target_ic50_M")
        off_target = _number(data, "off_target_ic50_M")
        result = {k: _text(data, k) for k in ("target_context", "off_target_context", "assay", "timepoint")}
        if result["target_context"].casefold() == result["off_target_context"].casefold():
            raise ValueError("A tissue margin needs distinct target and off-target contexts")
        result.update(target_ic50_M=target, off_target_ic50_M=off_target,
                      **normal_tissue_margin(target, off_target), unit="dimensionless")
    if not all(math.isfinite(v) for v in result.values() if isinstance(v, float)):
        raise ValueError("Assay inputs produced a non-finite result")
    return "modeled", result


def assess_treatment(renderer, evidence=None):
    """Return readiness and source-bound associations for a renderer receipt.

    The manifest is inline JSON. Source references are opaque identifiers. The
    caller owns file loading. Only the canonical inline payload is hash-verified
    here. Individual source files can be verified at their original repository.
    """
    study = _text(renderer, "study")
    volumes = {}
    for vol in renderer["volumes"]:
        key = (study, vol["patient"], vol["sample"], vol["sha256"])
        if vol["study"] != study or key in volumes:
            raise ValueError("Inconsistent renderer volume identity")
        volumes[key] = vol
    if evidence is None:
        records = []
    elif (isinstance(evidence, dict) and type(evidence.get("schema_version")) is int
          and evidence["schema_version"] == 1 and isinstance(evidence.get("records"), list)):
        records = evidence["records"]
    else:
        raise ValueError("Expected treatment evidence schema_version 1 with a records array")
    associations, ids = [], set()
    coverage = defaultdict(lambda: defaultdict(set))
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Treatment records must be objects")
        identifiers = {k: _text(record, k) for k in ("record_id", "study", "patient", "sample", "intervention")}
        key = (identifiers["study"], identifiers["patient"], identifiers["sample"], _digest(record, "volume_sha256"))
        if key not in volumes:
            raise ValueError("Treatment identity does not match a verified renderer volume")
        if identifiers["record_id"] in ids:
            raise ValueError("Duplicate treatment record ID")
        ids.add(identifiers["record_id"])
        region = record.get("region")
        if region is not None and (not isinstance(region, str)
                                   or volumes[key]["compartment_fractions"].get(region, 0) <= 0):
            raise ValueError("Treatment record refers to an absent compartment")
        kind = record.get("kind")
        if kind not in KINDS or (kind != "rna_response" and region is not None):
            raise ValueError("Specify a supported endpoint and evaluation scope")
        payload = record.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("Treatment record requires an inline payload")
        actual = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                                           allow_nan=False).encode("utf-8")).hexdigest()
        if actual != _digest(record, "payload_sha256"):
            raise ValueError("Treatment payload digest mismatch")
        evidence_class, result = _result(kind, payload, identifiers["intervention"])
        associations.append({
            **identifiers, "kind": kind, "volume_sha256": key[-1], "region": region,
            "geometry_evidence": "simulated", "spatial_scope": "scenario_compartment" if region else "specimen_context",
            "compartment_fraction": volumes[key]["compartment_fractions"][region] if region else None,
            "source_ref": _text(record, "source_ref"), "source_sha256": _digest(record, "source_sha256"),
            "payload_sha256": actual, "evidence_class": evidence_class, "result": result,
        })
        coverage[key][identifiers["intervention"]].add(kind)

    eligibility = []
    for key in sorted(volumes):
        for intervention, supplied in sorted((coverage[key] or {"": set()}).items()):
            eligibility.append({"study": study, "patient": key[1], "sample": key[2], "volume_sha256": key[3],
                                "intervention": intervention or None, "present": sorted(supplied),
                                "missing": sorted(set(KINDS) - supplied)})
    missing = sorted({kind for item in eligibility for kind in item["missing"]})
    if not volumes:
        missing = ["rendered_specimen"]
    return {"schema": "treatment.v1", "schema_version": 1, "study": study,
            "status": "awaiting_evidence" if not associations else ("partial" if missing else "linked"),
            "associations": sorted(associations, key=lambda a: a["record_id"]), "run_eligibility": eligibility,
            "missing_inputs": missing,
            "required_inputs": [REQUIREMENTS.get(k, "a verified renderer volume with specimen identity") for k in missing],
            "counts": {"volumes": len(volumes), "associations": len(associations),
                       **{kind: sum(a["kind"] == kind for a in associations) for kind in KINDS}}}
