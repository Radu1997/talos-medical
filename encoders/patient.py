"""Upstream patient feature encoders for genomic, protein and volume inference endpoints.

This is an onkorag endpoint contract, not a native AlphaGenome or HF serverless API.
The endpoint owns model-specific preprocessing and inference; revisions are pinned.
"""
from __future__ import annotations

import base64
from copy import deepcopy
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlparse

import numpy as np

from onkorag.encoders.base import ModalityEncoder
from onkorag.core.config import PatientEncoderCfg
from onkorag.integrations.http import ProviderError, post_json

TASKS = {"genomics": "score_variants", "protein": "score_protein_variant",
         "radiology": "embed_volume"}
AA = set("ACDEFGHIKLMNPQRSTVWY")
MAX_VOLUME_BYTES = 32 * 1024 * 1024


def _fields(value, required):
    if not isinstance(value, dict) or set(value) != set(required):
        raise ValueError("Patient encoder input fields do not match the documented schema")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_inputs(modality, value, asset_root):
    """Project explicit input fields only; never serialize a PatientCase or its label."""
    value = deepcopy(value)
    if modality == "genomics":
        _fields(value, {"assembly", "tissue", "variants"})
        if value["assembly"] not in {"GRCh37", "GRCh38"} or not _text(value["tissue"]):
            raise ValueError("Genomics requires GRCh37/GRCh38 and a tissue ontology identifier")
        if not isinstance(value["variants"], list) or not 1 <= len(value["variants"]) <= 1000:
            raise ValueError("Supply 1 to 1000 genomic variants")
        for v in value["variants"]:
            _fields(v, {"chrom", "pos", "ref", "alt"})
            if (v["chrom"] not in {f"chr{i}" for i in range(1, 23)} | {"chrX", "chrY", "chrM"}
                    or type(v["pos"]) is not int or v["pos"] < 1
                    or any(not _text(v[k]) or not set(v[k]) <= set("ACGT") for k in ("ref", "alt"))
                    or v["ref"] == v["alt"]):
                raise ValueError("Invalid variant: use 1-based positions and uppercase anchored DNA alleles")
    elif modality == "protein":
        _fields(value, {"accession", "sequence", "position", "ref", "alt"})
        seq, pos = value["sequence"], value["position"]
        if (not _text(value["accession"]) or not _text(seq) or not set(seq) <= AA
                or type(pos) is not int or not 1 <= pos <= len(seq)
                or not isinstance(value["ref"], str) or value["ref"] not in AA
                or not isinstance(value["alt"], str) or value["alt"] not in AA
                or seq[pos - 1] != value["ref"] or value["ref"] == value["alt"]):
            raise ValueError("Invalid protein substitution or reference residue mismatch")
    elif modality == "radiology":
        _fields(value, {"volume_file", "modality", "spacing_mm", "orientation", "units"})
        if value["modality"] not in {"CT", "MR"} or value["orientation"] != "RAS":
            raise ValueError("Radiology requires CT/MR and a volume reoriented to RAS")
        expected_units = "HU" if value["modality"] == "CT" else "arbitrary"
        if value["units"] != expected_units:
            raise ValueError("Radiology units must be HU for CT or arbitrary for MR")
        try:
            spacing = np.asarray(value["spacing_mm"], dtype=float)
        except (TypeError, ValueError):
            raise ValueError("Invalid voxel spacing") from None
        if spacing.shape != (3,) or not np.isfinite(spacing).all() or (spacing <= 0).any():
            raise ValueError("Invalid voxel spacing")
        root = Path(asset_root).resolve()
        if not _text(value["volume_file"]):
            raise ValueError("volume_file must be a relative NPY path")
        path = (root / value.pop("volume_file")).resolve()
        if not path.is_relative_to(root) or path.suffix.lower() != ".npy":
            raise ValueError("Volume must be an NPY file within the input manifest directory")
        if path.stat().st_size > MAX_VOLUME_BYTES:
            raise ValueError("Volume exceeds the 32 MiB synchronous adapter limit")
        raw = path.read_bytes()
        try:
            volume = np.load(io.BytesIO(raw), allow_pickle=False)
            if (volume.ndim != 3 or not all(volume.shape) or volume.dtype.kind not in "fiu"
                    or not np.isfinite(volume).all()):
                raise ValueError()
        except (ValueError, TypeError, EOFError):
            raise ValueError("Volume must be a finite numeric 3D NPY array") from None
        value["spacing_mm"] = spacing.tolist()
        value["volume_npy_base64"] = base64.b64encode(raw).decode("ascii")
        value["volume_sha256"] = hashlib.sha256(raw).hexdigest()
    else:
        raise ValueError("Unsupported patient encoder modality")
    return value


class PatientEncoderAdapter:
    """Synchronous, cached dedicated-endpoint client. Failures never become missing data."""

    def __init__(self, modality, cfg: PatientEncoderCfg, egress):
        if modality not in TASKS:
            raise ValueError("Unsupported patient encoder modality")
        if (type(cfg.dimensions) is not int or cfg.dimensions < 1
                or not all(_text(x) for x in (cfg.endpoint, cfg.model, cfg.revision,
                                              cfg.preprocessing_version))
                or not np.isfinite(cfg.timeout) or cfg.timeout <= 0):
            raise ValueError("Patient encoder endpoints require model, revision, preprocessing_version, dimensions and timeout")
        parsed = urlparse(cfg.endpoint)
        egress.check(cfg.endpoint)
        if (parsed.scheme not in {"http", "https"} or parsed.username or parsed.password
                or parsed.query or parsed.fragment
                or (parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1"})):
            raise ValueError("Patient encoder endpoint must use HTTPS without credentials/query/fragment")
        # Freeze feature configuration for the lifetime of this adapter/calibration run.
        self.cfg, self.modality, self.egress = replace(cfg), modality, egress
        self._cache = {}

    def infer(self, inputs, *, asset_root="."):
        normalized = validate_inputs(self.modality, inputs, asset_root)
        request = {"schema_version": "foundation/v1", "task": TASKS[self.modality],
                   "model": self.cfg.model, "revision": self.cfg.revision,
                   "preprocessing_version": self.cfg.preprocessing_version,
                   "dimensions": self.cfg.dimensions, "inputs": normalized}
        fingerprint = hashlib.sha256(json.dumps(request, sort_keys=True, separators=(",", ":"),
                                                allow_nan=False).encode()).hexdigest()
        if fingerprint in self._cache:
            return deepcopy(self._cache[fingerprint])
        request["input_hash"] = fingerprint
        try:
            data = post_json(self.cfg.endpoint, {"inputs": request}, self.cfg.token(),
                             self.cfg.timeout, self.egress)
        except ProviderError as exc:
            raise ProviderError(f"{self.modality} patient encoder endpoint: {exc}") from None
        try:
            if not isinstance(data, dict):
                raise ValueError()
            for key in ("schema_version", "task", "model", "revision", "preprocessing_version", "input_hash"):
                if data.get(key) != request[key]:
                    raise ValueError()
            if data.get("status") != "ok" or not _text(data.get("request_id")):
                raise ValueError()
            # Endpoint must check reference assembly/sequence or model-specific image QC.
            if data.get("quality_checks", {}).get("passed") is not True:
                raise ValueError()
            vector = np.asarray(data["features"], dtype=float)
            if vector.shape != (self.cfg.dimensions,) or not np.isfinite(vector).all():
                raise ValueError()
        except (TypeError, ValueError, KeyError, AttributeError):
            raise ProviderError(f"{self.modality} endpoint returned invalid features, provenance or quality checks") from None
        # Retain only our contract fields: arbitrary provider text is not clinical evidence.
        result = {key: request[key] for key in ("schema_version", "task", "model", "revision",
                                               "preprocessing_version", "input_hash")}
        result.update(status="ok", request_id=data["request_id"], features=vector.tolist(),
                      quality_checks={"passed": True})
        self._cache[fingerprint] = result
        return deepcopy(result)


class PatientEncoder(ModalityEncoder):
    def __init__(self, adapter, inputs_by_case, asset_root):
        self.adapter, self.inputs = adapter, deepcopy(inputs_by_case)
        self.asset_root = asset_root
        # Retain feature names for compatibility with existing trained artifacts.
        self.name, self.dim = "foundation_" + adapter.modality, adapter.cfg.dimensions
        self.results = {}

    def available(self, case):
        return case.pseudonym in self.inputs

    def _encode(self, case):
        result = self.adapter.infer(self.inputs[case.pseudonym], asset_root=self.asset_root)
        self.results[case.pseudonym] = result
        return np.array(result["features"])

    def report(self, pseudonym):
        return deepcopy(self.results.get(pseudonym, {"status": "missing_input", "model": self.adapter.cfg.model,
                                                   "revision": self.adapter.cfg.revision}))


def build_patient_encoders(config, egress, *, case_key=lambda value: value):
    encoders = []
    for modality, cfg in sorted(config.patient_encoders.items()):
        if not cfg.enabled:
            continue
        if not cfg.inputs_file:
            raise ValueError(f"Set [patient_encoders.{modality}].inputs_file")
        path = Path(cfg.inputs_file)
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or any(not isinstance(v, dict) for v in data.values()):
            raise ValueError("Patient encoder input manifest must map case IDs to input objects")
        encoders.append(PatientEncoder(PatientEncoderAdapter(modality, cfg, egress),
                                         {case_key(k): v for k, v in data.items()}, path.parent))
    return encoders
