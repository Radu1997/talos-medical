"""Persist specimen-linked spatial count matrices for the synthetic cohort.

The existing spatial generator owns tissue geometry. This reviewed adapter owns
cohort IO and compact NumPy persistence; the screened pure function owns counts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from onkorag.imaging.spatial_counts import generate_spatial_counts
from onkorag.imaging.synthetic_spatial import CELL_TYPES, generate_spatial

ROOT = Path(__file__).resolve().parents[3]
COHORT = ROOT / "experiments/synthetic-patient-cohort-1000"
OUT = COHORT / "spatial"
PANEL = ROOT / "data/targets/target_panel.json"
REFERENCE = ROOT / "experiments/spatial-reference/priors.json"
SCHEMA = "talos.spatial-transcriptomics.v1"


def panel_genes(available_genes, target_genes):
    """Return the lexical marker/target panel, failing on missing RNA columns."""
    available = {str(gene) for gene in available_genes}
    markers = {gene for panels in CELL_TYPES.values() for gene in panels[0]}
    genes = sorted(markers | set(target_genes))
    missing = sorted(set(genes) - available)
    if missing:
        raise ValueError("RNA panel is missing genes: " + ",".join(missing))
    return genes


def _seed(patient):
    return int(hashlib.sha256(("spatial-geometry|" + patient).encode("utf-8")).hexdigest()[:16], 16)


def build_patient(record, expression_matrix, gene_names, target_genes, reference_priors, size=16):
    """Build all timestamp samples for one existing cohort record without IO."""
    patient = record["synthetic_person_id"]
    genes = panel_genes(gene_names, target_genes)
    gene_index = {str(gene): index for index, gene in enumerate(gene_names)}
    row_index = record["rna_index"]
    bulk = {gene: float(expression_matrix[row_index, gene_index[gene]]) for gene in genes}
    references = {gene: reference_priors[gene] for gene in genes if gene in reference_priors}
    baseline = float(record["baseline_ftv_cm3"])
    if not np.isfinite(baseline) or baseline <= 0:
        raise ValueError("baseline FTV must be positive")
    samples = []
    for visit in record["visits"]:
        day = visit["day"]
        ftv = float(visit["ftv_cm3"])
        if not np.isfinite(ftv) or ftv < 0:
            raise ValueError("visit FTV must be finite and nonnegative")
        growth = (ftv / baseline) ** (1.0 / 3.0)
        geometry = generate_spatial([], size=size, seed=_seed(patient), growth=growth)
        composition = {name: geometry["composition"][name].tolist() for name in CELL_TYPES}
        specimen = patient + "-spatial-day-" + str(day)
        sample = generate_spatial_counts(
            {"patient": patient, "day": day, "date": visit["date"], "specimen": specimen},
            composition, bulk, references,
        )
        sample["ftv_cm3"] = ftv
        sample["geometry_growth"] = growth
        sample["expression_reference"] = record["rna_reference"]
        samples.append(sample)
    return samples


def pack_samples(samples):
    """Convert timestamp samples to compact, string-safe NumPy arrays."""
    if not samples:
        raise ValueError("at least one timestamp sample is required")
    genes = samples[0]["genes"]
    spots = samples[0]["spots"]
    coordinates = [(spot["row"], spot["column"]) for spot in spots]
    for sample in samples:
        if sample["genes"] != genes or len(sample["spots"]) != len(spots):
            raise ValueError("sample panels and grids must align")
        if [(spot["row"], spot["column"]) for spot in sample["spots"]] != coordinates:
            raise ValueError("sample coordinates must align")
    return {
        "schema": np.array(SCHEMA),
        "sample_ids": np.array([sample["sample_id"] for sample in samples]),
        "patients": np.array([sample["patient"] for sample in samples]),
        "days": np.array([sample["day"] for sample in samples], dtype=np.int16),
        "dates": np.array([sample["date"] for sample in samples]),
        "specimens": np.array([sample["specimen"] for sample in samples]),
        "expression_references": np.array([sample["expression_reference"] for sample in samples]),
        "ftv_cm3": np.array([sample["ftv_cm3"] for sample in samples], dtype=np.float64),
        "geometry_growth": np.array([sample["geometry_growth"] for sample in samples], dtype=np.float64),
        "genes": np.array(genes),
        "reference_genes": np.array(samples[0]["reference_genes"]),
        "spot_ids": np.array([[spot["spot_id"] for spot in sample["spots"]] for sample in samples]),
        "rows": np.array([spot["row"] for spot in spots], dtype=np.int16),
        "columns": np.array([spot["column"] for spot in spots], dtype=np.int16),
        "x": np.array([spot["x"] for spot in spots], dtype=np.float32),
        "y": np.array([spot["y"] for spot in spots], dtype=np.float32),
        "cell_types": np.array([[spot["cell_type"] for spot in sample["spots"]] for sample in samples]),
        "tissue_classes": np.array([[spot["tissue_class"] for spot in sample["spots"]] for sample in samples]),
        "counts": np.array(
            [[spot["counts"] for spot in sample["spots"]] for sample in samples], dtype=np.uint16),
    }


def save_patient(samples, path, artifact_root=OUT):
    """Atomically save one patient's timestamp arrays and return manifest rows."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    np.savez_compressed(temporary, **pack_samples(samples))
    temporary.replace(path)
    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    relative = path.relative_to(artifact_root).as_posix()
    rows = []
    for index, sample in enumerate(samples):
        rows.append({
            "sample_id": sample["sample_id"], "patient": sample["patient"],
            "day": sample["day"], "date": sample["date"], "specimen": sample["specimen"],
            "artifact": relative, "array_index": index, "sha256": sha256,
            "spots": len(sample["spots"]), "genes": len(sample["genes"]),
            "expression_reference": sample["expression_reference"],
            "ftv_cm3": sample["ftv_cm3"], "geometry_growth": sample["geometry_growth"],
        })
    return rows


def load_inputs():
    """Load the existing cohort without modifying any source artifact."""
    records = [json.loads(line) for line in (COHORT / "cohort.jsonl").read_text(encoding="utf-8").splitlines() if line]
    with np.load(COHORT / "rna.npz", allow_pickle=False) as rna:
        expression = rna["expression"]
        gene_names = [str(gene) for gene in rna["genes"]]
    targets = [row["gene"] for row in json.loads(PANEL.read_text(encoding="utf-8"))["targets"]]
    reference_document = json.loads(REFERENCE.read_text(encoding="utf-8"))
    references = {row["gene"]: row for row in reference_document["targets"]}
    return records, expression, gene_names, targets, references


def spatial_index():
    """Return the bounded patient/day/gene choices exposed by the frontend."""
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (OUT / "samples.jsonl").read_text(encoding="utf-8").splitlines() if line]
    return {
        "patients": sorted({row["patient"] for row in rows}),
        "days": sorted({row["day"] for row in rows}),
        "genes": manifest["gene_panel"],
        "grid": manifest["grid"],
    }


def _patient_artifact(patient):
    if (not isinstance(patient, str) or len(patient) != 9 or not patient.startswith("SYN-")
            or not patient[4:].isdigit()):
        raise ValueError("invalid spatial patient")
    path = OUT / "samples" / (patient + ".npz")
    if not path.is_file():
        raise ValueError("spatial patient not found")
    return path


def read_patient_timeline(patient):
    """Read only the canonical timestamp linkage, without exposing count matrices."""
    path = _patient_artifact(patient)
    with np.load(path, allow_pickle=False) as data:
        order = np.argsort(data["days"])
        return [{
            "patient": patient,
            "day": int(data["days"][index]),
            "date": str(data["dates"][index]),
            "ftv_cm3": float(data["ftv_cm3"][index]),
            "sample_id": str(data["sample_ids"][index]),
        } for index in order]


def read_sample(patient, day):
    """Read exactly one validated patient timestamp from its compressed artifact."""
    if not isinstance(day, int) or isinstance(day, bool) or not 0 <= day <= 10000:
        raise ValueError("invalid spatial day")
    path = _patient_artifact(patient)
    sample_id = patient + "-spatial-day-" + str(day) + "-spatial"
    with np.load(path, allow_pickle=False) as data:
        matches = np.flatnonzero(data["sample_ids"] == sample_id)
        if len(matches) != 1:
            raise ValueError("spatial timestamp not found")
        index = int(matches[0])
        genes = [str(gene) for gene in data["genes"]]
        spots = []
        for spot_index in range(len(data["rows"])):
            spots.append({
                "spot_id": str(data["spot_ids"][index, spot_index]),
                "row": int(data["rows"][spot_index]),
                "column": int(data["columns"][spot_index]),
                "x": float(data["x"][spot_index]), "y": float(data["y"][spot_index]),
                "cell_type": str(data["cell_types"][index, spot_index]),
                "tissue_class": str(data["tissue_classes"][index, spot_index]),
                "counts": [int(value) for value in data["counts"][index, spot_index]],
            })
        return {
            "schema": str(data["schema"]), "sample_id": sample_id,
            "patient": patient, "day": day, "date": str(data["dates"][index]),
            "specimen": str(data["specimens"][index]), "genes": genes,
            "reference_genes": [str(gene) for gene in data["reference_genes"]],
            "expression_reference": str(data["expression_references"][index]),
            "ftv_cm3": float(data["ftv_cm3"][index]),
            "geometry_growth": float(data["geometry_growth"][index]),
            "spots": spots,
        }


def materialize(patient=None, day=None, size=16):
    """Materialize one patient/timestamp or the complete cohort."""
    if day is not None and patient is None:
        raise ValueError("a day slice requires a patient")
    records, expression, gene_names, targets, references = load_inputs()
    if patient is not None:
        records = [record for record in records if record["synthetic_person_id"] == patient]
        if not records:
            raise ValueError("unknown patient")
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, record in enumerate(records):
        samples = build_patient(record, expression, gene_names, targets, references, size=size)
        if day is not None:
            samples = [sample for sample in samples if sample["day"] == day]
            if not samples:
                raise ValueError("unknown patient day")
        path = OUT / "samples" / (record["synthetic_person_id"] + ".npz")
        rows.extend(save_patient(samples, path))
        if (index + 1) % 50 == 0 or index + 1 == len(records):
            print(json.dumps({"patients_written": index + 1, "patients_total": len(records),
                              "samples_written": len(rows)}), flush=True)
    sample_text = "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in rows)
    (OUT / "samples.jsonl").write_text(sample_text, encoding="utf-8")
    genes = panel_genes(gene_names, targets)
    manifest = {
        "schema": "talos.spatial-transcriptomics-cohort.v1",
        "patients": len({row["patient"] for row in rows}),
        "samples": len(rows), "spots": sum(row["spots"] for row in rows),
        "genes": len(genes), "gene_panel": genes, "grid": [size, size],
        "files": len({row["artifact"] for row in rows}),
        "reference": "Visium_Human_Breast_Cancer",
        "reference_role": "target_compartment_prior_only",
        "expression_reference": "existing baseline bulk RNA row; reused at each timestamp",
        "source_cohort_modified": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2), flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--patient")
    parser.add_argument("--day", type=int)
    parser.add_argument("--size", type=int, default=16)
    args = parser.parse_args()
    materialize(patient=args.patient, day=args.day, size=args.size)


if __name__ == "__main__":
    main()
