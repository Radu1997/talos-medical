"""Verify a published reconstruction and expose its simulated compartments."""

import hashlib
import json
from pathlib import Path
import re

import numpy as np

from onkorag.core.artifacts import file_sha256


CLASSES = {0: "stroma", 1: "tumour", 2: "necrotic"}


def _read_report(location):
    path = Path(location).resolve(strict=True)
    if path.is_dir():
        path = (path / "report.json").resolve(strict=True)
    content = path.read_bytes()
    report = json.loads(content)
    files = report["files"]
    if not isinstance(files, dict) or "predictions.jsonl" not in files:
        raise ValueError(f"Missing prediction manifest in {path}")
    for name, digest in files.items():
        if Path(name).name != name or name in (".", "..") or "\\" in name:
            raise ValueError(f"Invalid artifact name {name!r}")
        artifact = (path.parent / name).resolve(strict=True)
        if artifact.parent != path.parent or file_sha256(artifact) != digest:
            raise ValueError(f"Unverified renderer artifact {name!r}")
    return report, path, hashlib.sha256(content).hexdigest()


def _predictions(directory):
    records = {}
    with (directory / "predictions.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            sample = row["sample"]
            if not isinstance(sample, str) or not sample or sample in records:
                raise ValueError("Missing or repeated specimen in renderer predictions")
            if not isinstance(row["patient"], str) or not row["patient"] or row["split"] not in ("train", "test"):
                raise ValueError(f"Invalid patient or split for {sample!r}")
            records[sample] = row
    return records


def _volume(path, size, info):
    shape = (size, size, size)
    with np.load(path, allow_pickle=False) as arrays:
        labels = arrays["tissue_class"]
        if labels.dtype.kind not in "ui" or labels.shape != shape or not np.isin(labels, list(CLASSES)).all():
            raise ValueError(f"Unsupported tissue class grid in {path.name}")
        for name in ("oxygen", "protein_field", "section", "noisy_section"):
            field = arrays[name]
            expected = shape if name in ("oxygen", "protein_field") else shape[1:]
            if field.dtype.kind not in "uif" or field.shape != expected or not np.isfinite(field).all():
                raise ValueError(f"Invalid {name} field in {path.name}")
        section = arrays["section_z"]
        if section.shape or section.dtype.kind not in "iu" or not 1 <= int(section) < size-1 or int(section) != info["section_z"]:
            raise ValueError(f"Inconsistent section depth in {path.name}")
        fractions = {name: float(np.mean(labels == value)) for value, name in CLASSES.items()}
    if "simulated_viable_fraction" in info and not np.isclose(info["simulated_viable_fraction"], fractions["tumour"]):
        raise ValueError(f"Viable fraction disagrees with labels in {path.name}")
    return fractions


def _verified_source_study(metadata_path, run):
    content = Path(metadata_path).read_bytes()
    fingerprint = hashlib.sha256(content).hexdigest()
    if run["inputs_sha256"].get("study.json") != fingerprint:
        raise ValueError("Source study metadata differs from the molecular input fingerprint")
    study = json.loads(content)
    if study["studyId"] != run["study"]:
        raise ValueError("Molecular study ID differs from source metadata")
    provenance = study["provenance"]
    expected_join = "identical study sample barcode and patient barcode; aliquot identity unknown"
    if (provenance["gene"] != run["gene"] or provenance["join"] != expected_join
            or not isinstance(provenance["gdc_study"], str) or not provenance["gdc_study"]
            or not isinstance(provenance["assay_study"], str) or not provenance["assay_study"]
            or not re.fullmatch(r"[a-f0-9]{64}", provenance["gdc_sha256"])):
        raise ValueError("Unsupported or incomplete source study crosswalk")
    return {"study": provenance["gdc_study"], "fhir_sha256": provenance["gdc_sha256"],
            "method": "exact_patient_and_specimen", "study_metadata_sha256": fingerprint,
            "assay_study": provenance["assay_study"], "join": provenance["join"]}


def describe_renderer(run_dir, tissue_report=None, source_metadata=None):
    """Return JSON-compatible specimen references for the requested molecular run.

    An optional calibration receipt selects the calibrated geometry. Its parent
    fingerprint and specimen identities must match the molecular run. Equal
    basenames in adjacent runs carry no identity information.
    """
    molecular, parent_path, parent_sha = _read_report(run_dir)
    run = molecular["run"]
    if "variants.json" not in molecular["files"]:
        raise ValueError("Missing molecular variant manifest")
    if molecular["volume_assumptions"]["classes"] != {str(k): v for k, v in CLASSES.items()}:
        raise ValueError("Unknown tissue label convention")
    selected, selected_path = molecular, parent_path
    original_rows = _predictions(parent_path.parent)
    rows = original_rows
    tissue_sha = None
    if tissue_report is not None:
        selected, selected_path, tissue_sha = _read_report(tissue_report)
        if selected["inputs"]["molecular_report_sha256"] != parent_sha:
            raise ValueError("Tissue calibration refers to a different molecular report")
        rows = _predictions(selected_path.parent)
        for sample, row in rows.items():
            original = original_rows.get(sample)
            if original is None or (row["patient"], row["split"]) != (original["patient"], original["split"]):
                raise ValueError(f"Calibration lineage differs for specimen {sample!r}")
    volumes = []
    seen_samples, seen_files = set(), set()
    for info in selected["volumes"]:
        name, sample = info["file"], info["sample"]
        if name not in selected["files"] or selected["files"][name] != info["sha256"]:
            raise ValueError(f"Volume digest disagrees with the manifest for {name!r}")
        if name in seen_files or sample in seen_samples:
            raise ValueError("Repeated renderer volume or specimen")
        seen_files.add(name)
        seen_samples.add(sample)
        if sample not in rows or rows[sample]["split"] != "test":
            raise ValueError(f"Volume lacks a held-out specimen match for {sample!r}")
        path = selected_path.parent / name
        fractions = _volume(path, run["size"], info)
        volumes.append({"study": run["study"], "sample": sample, "patient": rows[sample]["patient"],
                        "split": rows[sample]["split"], "path": str(path), "sha256": info["sha256"],
                        "shape_zyx": [run["size"]] * 3, "axes": "zyx", "spacing_mm": None,
                        "evidence_class": "simulated", "compartment_fractions": fractions})
    source_study = _verified_source_study(source_metadata, run) if source_metadata is not None else None
    return {"schema": "renderer.v1", "study": run["study"], "gene": run["gene"],
            "source_study": source_study,
            "molecular_report_sha256": parent_sha, "tissue_report_sha256": tissue_sha,
            "geometry_source": "cellularity_calibrated" if tissue_sha else "prior_geometry",
            "molecular_report": str(parent_path), "geometry_report": str(selected_path),
            "assay_profiles": run["profiles"], "volumes": volumes}
