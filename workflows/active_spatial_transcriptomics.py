"""Mechanistic spatial RNA for the active 1,000-patient synthetic MRI cohort.

The canonical cohort and its 16x16 timestamp tissue geometry are read-only. A
single-z transport domain preserves that exact 2D geometry, so the existing 512px
MRI renderer and the new counts remain spatially aligned. This is not a VAE MRI
or a measured 3D assay. Counts, transport fields and specimens are model output.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import math
import os
from pathlib import Path
import re

import numpy as np

from onkorag.imaging.spatial_counts import TISSUE
from onkorag.imaging.spatial_mechanistic import (
    GENE_PANEL, TransportParameters, biochemical_log2_changes, derive_tissue_fields,
    model_contract, sample_spatial_counts, solve_transport,
)
from onkorag.imaging.native_tissue_mri import native_geometry, native_tissue_mri_png, pool_geometry
from onkorag.imaging.synthetic_mri import _TISSUE_SIGNAL, timestamp_mri_png
from onkorag.imaging.synthetic_spatial import CELL_TYPES, dominant_tissue, generate_spatial

ROOT = Path(__file__).resolve().parents[3]
COHORT = ROOT / "experiments/synthetic-patient-cohort-1000"
OUT = COHORT / "spatial-mechanistic"
PANEL = ROOT / "data/targets/target_panel.json"
REFERENCE = ROOT / "experiments/spatial-reference/priors.json"
SCHEMA = "talos.active-mechanistic-spatial.v1"
COHORT_SCHEMA = "talos.active-mechanistic-spatial-cohort.v1"
VOXEL_SIZE_UM = 175.0


def _patient_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"SYN-[0-9]{5}", value):
        raise ValueError("invalid active-cohort patient")
    return value


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
                         encoding="utf-8")
    temporary.replace(path)


def _seed(patient):
    # Exactly the canonical spatial generator's patient seed.
    return int(hashlib.sha256(("spatial-geometry|" + patient).encode()).hexdigest()[:16], 16)


def _count_seed(patient, day):
    return int.from_bytes(hashlib.sha256(f"{SCHEMA}|{patient}|{day}".encode()).digest()[:8], "big") & (2**63 - 1)


def panel_genes(available_genes, target_genes):
    genes = tuple(sorted(set(GENE_PANEL) | set(target_genes)))
    if not set(target_genes).issubset(available_genes):
        raise ValueError("the active cohort lacks required target RNA columns")
    return genes


def _validate_visit(visit):
    if not isinstance(visit, dict) or isinstance(visit.get("day"), bool) or not isinstance(
            visit.get("day"), int) or visit["day"] < 0:
        raise ValueError("invalid active-cohort visit day")
    try:
        date.fromisoformat(visit["date"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("invalid active-cohort visit date") from None
    ftv = visit.get("ftv_cm3")
    if isinstance(ftv, bool) or not isinstance(ftv, (int, float)) or not math.isfinite(ftv) or ftv < 0:
        raise ValueError("visit FTV must be finite and nonnegative")


def load_inputs(cohort_dir=COHORT, panel_path=PANEL, reference_path=REFERENCE):
    """Validate and load the exact cohort serving the existing MRI + Spatial view."""
    cohort_dir, panel_path, reference_path = Path(cohort_dir), Path(panel_path), Path(reference_path)
    manifest = _json(cohort_dir / "manifest.json")
    if manifest.get("schema") != "synthetic-patient-cohort.v1" or manifest.get(
            "records") != 1000 or manifest.get("timeline_rows") != 4000 or manifest.get(
            "clinical_release") is not False or manifest.get("synthetic_person") is not True:
        raise ValueError("the previously active 1,000-patient synthetic cohort is required")
    records = [_json_line(line) for line in (cohort_dir / "cohort.jsonl").read_text(
        encoding="utf-8").splitlines() if line]
    if len(records) != manifest["records"] or len({row.get("synthetic_person_id") for row in records}) != len(records):
        raise ValueError("active-cohort patient identities are incomplete")
    targets = [row["gene"] for row in _json(panel_path)["targets"]]
    reference_document = _json(reference_path)
    if reference_document.get("clinical_release") is not False or reference_document.get(
            "reference") != "Visium_Human_Breast_Cancer":
        raise ValueError("unexpected spatial reference atlas")
    priors = {}
    for row in reference_document["targets"]:
        value = row.get("tumor_stroma_log2_ratio")
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            priors[row["gene"]] = float(value)
    with np.load(cohort_dir / "rna.npz", allow_pickle=False) as rna:
        expression = np.asarray(rna["expression"], dtype=np.float64)
        gene_names = tuple(str(gene) for gene in rna["genes"])
    if expression.ndim != 2 or expression.shape != (len(records), len(gene_names)) or not np.isfinite(
            expression).all() or np.any(expression < 0):
        raise ValueError("active-cohort synthetic bulk RNA is invalid")
    genes = panel_genes(set(gene_names), targets)
    indices = {gene: index for index, gene in enumerate(gene_names)}
    medians = np.median(expression, axis=0)
    baseline = np.zeros((len(records), len(genes)), dtype=np.float32)
    missing_bulk = []
    for column, gene in enumerate(genes):
        if gene not in indices:
            missing_bulk.append(gene)
            continue
        index = indices[gene]
        baseline[:, column] = np.clip(np.log2(
            (expression[:, index] + 0.001) / (medians[index] + 0.001)), -4, 4)
    for row in records:
        _patient_id(row["synthetic_person_id"])
        baseline_ftv = row.get("baseline_ftv_cm3")
        if isinstance(baseline_ftv, bool) or not isinstance(baseline_ftv, (int, float)) or not math.isfinite(
                baseline_ftv) or baseline_ftv <= 0:
            raise ValueError("baseline FTV must be positive")
        if not isinstance(row.get("visits"), list) or len(row["visits"]) != 4:
            raise ValueError("each active-cohort patient must have four visits")
        for visit in row["visits"]:
            _validate_visit(visit)
        days = [visit["day"] for visit in row["visits"]]
        if days != sorted(days) or len(set(days)) != 4:
            raise ValueError("active-cohort visits must be unique and ordered")
        if isinstance(row.get("rna_index"), bool) or not isinstance(row["rna_index"], int) or not 0 <= row[
                "rna_index"] < len(records):
            raise ValueError("invalid active-cohort RNA linkage")
        schedule = row.get("exposure_schedule", [])
        if not isinstance(schedule, list):
            raise ValueError("active-cohort exposure schedule must be a list")
        for exposure in schedule:
            if not isinstance(exposure, dict) or exposure.get("synthetic") is not True or not isinstance(
                    exposure.get("agent"), str) or not exposure["agent"]:
                raise ValueError("only explicitly synthetic named exposures are supported")
            dose = exposure.get("dose_uM")
            if isinstance(dose, bool) or not isinstance(dose, (int, float)) or not math.isfinite(dose) or dose < 0:
                raise ValueError("invalid synthetic exposure dose")
            if isinstance(exposure.get("day"), bool) or not isinstance(exposure.get("day"), int) or exposure["day"] < 0:
                raise ValueError("invalid synthetic exposure day")
    return {
        "records": records, "genes": genes, "baseline_log2": baseline,
        "missing_bulk_genes": missing_bulk, "spatial_priors": priors,
        "reference_genes": sorted(priors), "manifest": manifest,
        "source_sha256": {
            "cohort.jsonl": _sha256(cohort_dir / "cohort.jsonl"),
            "rna.npz": _sha256(cohort_dir / "rna.npz"),
            "manifest.json": _sha256(cohort_dir / "manifest.json"),
            "target_panel.json": _sha256(panel_path), "spatial_priors.json": _sha256(reference_path),
        },
    }


def _json_line(line):
    value = json.loads(line)
    if not isinstance(value, dict):
        raise ValueError("cohort rows must be objects")
    return value


def _geometry_hash(composition):
    digest = hashlib.sha256()
    for name in CELL_TYPES:
        digest.update(name.encode())
        digest.update(np.asarray(composition[name], dtype="<f8").tobytes())
    return digest.hexdigest()


def tissue_from_geometry(geometry, parameters):
    """Preserve canonical 2D spots in a one-z transport domain (not a fake 3D MRI)."""
    composition = geometry["composition"]
    classes = dominant_tissue(geometry)
    signal = np.zeros(classes.shape, dtype=np.float64)
    for name, value in _TISSUE_SIGNAL.items():
        signal[classes == name] = value
    mask = np.isin(classes, ("tumour", "necrotic")).astype(np.float64)
    tissue = derive_tissue_fields(signal[None], mask[None], seed=0, parameters=parameters)
    tumour = np.clip(composition["tumour"] + composition["necrotic"], 0, 1)
    tissue.update({
        "tumour_fraction": tumour[None].astype(np.float64),
        "rim_fraction": np.clip((composition["fibroblast"] + composition["immune"]) *
                                (1 - tumour), 0, 1)[None],
        "ecm_fraction": np.asarray(composition["fibroblast"], dtype=np.float64)[None],
        "vascular_fraction": (0.18 * np.asarray(composition["endothelial"], dtype=np.float64))[None],
        "necrotic_fraction_prior": np.asarray(composition["necrotic"], dtype=np.float64)[None],
    })
    return tissue, classes


def _exposure(record, day):
    selected = [row for row in record.get("exposure_schedule", []) if row["day"] == day]
    agents = sorted({row["agent"] for row in selected})
    if len(agents) > 1:
        raise ValueError("this generic transport scenario cannot combine different agents at one visit")
    return {
        "agents": agents, "dose_umol_l": float(sum(row["dose_uM"] for row in selected)),
        "drug_exposed": bool(selected), "schedule_day_matched": bool(selected),
        "systemic_concentration_measured": False,
        "interpretation": "same-day synthetic exposure scenario; no later concentration is inferred",
    }


def build_patient(record, inputs, *, size=16, geometry_size=16, transport_steps=240, library_size=1200):
    """Generate one patient's visits, optionally pooling native tissue into 16x16 spots."""
    if type(size) is not int or size != 16:
        raise ValueError("the active MRI overlay requires its canonical 16x16 grid")
    if type(geometry_size) is not int or geometry_size < 16 or geometry_size % 16:
        raise ValueError("native geometry must be at least 16 and divisible by 16")
    patient = _patient_id(record["synthetic_person_id"])
    genes = inputs["genes"]
    baseline_ftv = float(record["baseline_ftv_cm3"])
    bulk = inputs["baseline_log2"][record["rna_index"]]
    molecular = record.get("molecular_features", {})
    regulatory = molecular.get("A_signed_log2_effects", []) if molecular.get("A_available") is True else []
    structural = molecular.get("B_expression_hypotheses", []) if molecular.get("B_available") is True else []
    samples = []
    for visit in record["visits"]:
        day, ftv = visit["day"], float(visit["ftv_cm3"])
        growth = (ftv / baseline_ftv) ** (1 / 3)
        if geometry_size == 16:
            geometry = generate_spatial([], size=size, seed=_seed(patient), growth=growth)
            transport_geometry = geometry
        else:
            geometry = native_geometry(patient, growth, size=geometry_size)
            transport_geometry = pool_geometry(geometry, size=size)
        exposure = _exposure(record, day)
        parameters = TransportParameters(
            voxel_size_um=VOXEL_SIZE_UM, steps=transport_steps,
            scenario_drug_umol_l=exposure["dose_umol_l"] if exposure["drug_exposed"] else 1.0,
        )
        tissue, classes = tissue_from_geometry(transport_geometry, parameters)
        transport = solve_transport(tissue, parameters, drug_exposed=exposure["drug_exposed"])
        ratio = ftv / baseline_ftv
        progression = ratio / (1 + ratio)
        expression = biochemical_log2_changes(
            tissue, transport, genes=genes, progression_fraction=progression,
            baseline_log2_expression=bulk, spatial_priors=inputs["spatial_priors"],
            regulatory_effects=regulatory, structural_hypotheses=structural,
        )
        observed = sample_spatial_counts(
            tissue, transport, expression["log2_changes"], genes=genes,
            seed=_count_seed(patient, day), spot_stride=(1, 1, 1),
            voxel_size_um=VOXEL_SIZE_UM, library_size=library_size,
        )
        rows, columns = observed["voxel_zyx"][:, 1], observed["voxel_zyx"][:, 2]
        tissue_classes = [str(classes[row, column]) for row, column in zip(rows, columns)]
        preview = {"patient": patient, "day": day, "native_geometry_size": geometry_size,
                   "geometry_growth": growth, "spots": [
            {"row": int(row), "column": int(column), "tissue_class": tissue_class}
            for row, column, tissue_class in zip(rows, columns, tissue_classes)
        ]}
        if geometry_size > 16:
            png = native_tissue_mri_png(preview, geometry=geometry)
            mri_source = f"native_{geometry_size}x{geometry_size}_tissue_fractions_512px_synthetic_MRI_not_VAE"
        else:
            png = timestamp_mri_png(preview)
            mri_source = "canonical_512px_renderer_from_the_same_16x16_tissue_grid"
        mri_sha256 = hashlib.sha256(png).hexdigest()
        z, y, x = observed["voxel_zyx"].T
        samples.append({
            "schema": SCHEMA, "sample_id": f"{patient}-spatial-day-{day}-spatial",
            "patient": patient, "day": day, "date": visit["date"],
            "specimen": f"{patient}-spatial-day-{day}", "genes": genes,
            "reference_genes": expression["spatial_reference_genes"],
            "expression_reference": record["rna_reference"], "ftv_cm3": ftv,
            "geometry_growth": growth, "tumor_volume_ratio": ratio,
            "native_geometry_size": geometry_size,
            "progression_fraction": progression,
            "progression_definition": "FTV/(FTV+baseline_FTV); logit equals log FTV ratio",
            "rows": rows, "columns": columns,
            "x": columns.astype(np.float32), "y": rows.astype(np.float32),
            "cell_types": np.array([
                max(CELL_TYPES, key=lambda name, row=row, column=column:
                    transport_geometry["composition"][name][row, column])
                for row, column in zip(rows, columns)
            ]),
            "tissue_classes": np.array(tissue_classes),
            "mri_render_sha256": mri_sha256, "geometry_sha256": _geometry_hash(geometry["composition"]),
            "transport_geometry_sha256": _geometry_hash(transport_geometry["composition"]),
            "mri_source": mri_source,
            "baseline_log2_expression": expression["baseline_log2_expression"],
            "log2_changes": expression["log2_changes"][:, z, y, x].T.astype(np.float32),
            "transport": transport, "exposure": exposure,
            "evidence_audit": expression["evidence_audit"],
            "accepted_regulatory_effects": expression["accepted_regulatory_effects"],
            "accepted_structural_hypotheses": expression["accepted_structural_hypotheses"],
            **observed, "observed": False, "clinical_release": False,
            "specimen_interpretation": "computational_specimen_no_physical_biospecimen",
        })
    return samples


def pack_samples(samples):
    if not samples:
        raise ValueError("at least one visit is required")
    samples = sorted(samples, key=lambda sample: sample["day"])
    first = samples[0]
    for sample in samples:
        if sample["patient"] != first["patient"] or sample["genes"] != first["genes"] or not np.array_equal(
                sample["rows"], first["rows"]) or not np.array_equal(sample["columns"], first["columns"]):
            raise ValueError("patient timestamps must retain the canonical spot grid")
    arrays = {
        "schema": np.array(SCHEMA), "genes": np.array(first["genes"]),
        "reference_genes": np.array(first["reference_genes"]),
        "rows": first["rows"].astype(np.int16), "columns": first["columns"].astype(np.int16),
        "voxel_zyx": first["voxel_zyx"], "coordinates_um": first["coordinates_um"],
        "baseline_log2_expression": first["baseline_log2_expression"],
        "observed": np.array(False), "clinical_release": np.array(False),
        "source_geometry": np.array(
            "native_tissue_geometry_mean_cell_fraction_pooled_to_16x16_single_z_not_VAE"
            if first["native_geometry_size"] > 16 else "canonical_16x16_tissue_grid_single_z_not_VAE"),
    }
    for name, key in (
        ("sample_ids", "sample_id"), ("patients", "patient"), ("dates", "date"),
        ("specimens", "specimen"), ("expression_references", "expression_reference"),
        ("mri_render_sha256", "mri_render_sha256"), ("geometry_sha256", "geometry_sha256"),
        ("transport_geometry_sha256", "transport_geometry_sha256"), ("mri_sources", "mri_source"),
    ):
        arrays[name] = np.array([sample[key] for sample in samples])
    for name, key, dtype in (
        ("days", "day", np.int16), ("ftv_cm3", "ftv_cm3", np.float64),
        ("geometry_growth", "geometry_growth", np.float64),
        ("native_geometry_size", "native_geometry_size", np.int16),
        ("tumor_volume_ratios", "tumor_volume_ratio", np.float64),
        ("progression_fractions", "progression_fraction", np.float64),
        ("accepted_regulatory_effects", "accepted_regulatory_effects", np.int16),
        ("accepted_structural_hypotheses", "accepted_structural_hypotheses", np.int16),
    ):
        arrays[name] = np.array([sample[key] for sample in samples], dtype=dtype)
    for name in (
        "counts", "log2_changes", "library_size", "expected_library_size", "rna_integrity",
        "oxygen", "drug", "tumour_fraction", "necrotic_fraction", "hypoxia",
        "dominant_compartment", "cell_types", "tissue_classes", "x", "y",
    ):
        arrays[name] = np.array([sample[name] for sample in samples])
    arrays["drug_exposed"] = np.array([sample["exposure"]["drug_exposed"] for sample in samples], dtype=np.bool_)
    arrays["drug_dose_umol_l"] = np.array([sample["exposure"]["dose_umol_l"] for sample in samples])
    arrays["exposure_json"] = np.array([json.dumps(sample["exposure"], sort_keys=True) for sample in samples])
    arrays["evidence_audit_json"] = np.array([
        json.dumps(sample["evidence_audit"], sort_keys=True, allow_nan=False) for sample in samples])
    for name, key in (("transport_dt_seconds", "dt_s"), ("transport_steps", "steps"),
                      ("transport_simulated_seconds", "simulated_seconds")):
        arrays[name] = np.array([sample["transport"][key] for sample in samples])
    return arrays


def save_patient(samples, path, artifact_root):
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"refusing to overwrite active-cohort artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp.npz")
    try:
        np.savez_compressed(temporary, **pack_samples(samples))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    digest, relative = _sha256(path), path.relative_to(artifact_root).as_posix()
    rows = []
    for sample in samples:
        rows.append({
            "sample_id": sample["sample_id"], "patient": sample["patient"], "day": sample["day"],
            "date": sample["date"], "specimen": sample["specimen"], "artifact": relative,
            "sha256": digest, "spots": len(sample["rows"]), "genes": len(sample["genes"]),
            "expression_reference": sample["expression_reference"], "ftv_cm3": sample["ftv_cm3"],
            "geometry_growth": sample["geometry_growth"], "mri_render_sha256": sample["mri_render_sha256"],
            "geometry_sha256": sample["geometry_sha256"],
            "transport_geometry_sha256": sample["transport_geometry_sha256"],
            "native_geometry_size": sample["native_geometry_size"],
            "mri_source": sample["mri_source"], "observed": False, "clinical_release": False,
        })
    return rows


def _resume_rows(output_dir, *, check_hashes=True):
    path = output_dir / "samples.jsonl"
    if not path.is_file():
        if (output_dir / "samples").exists() and any((output_dir / "samples").glob("*.npz")):
            raise ValueError("unindexed active-cohort artifacts require manual review")
        return []
    rows = [_json_line(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    verified = set()
    for row in rows:
        relative = row["artifact"]
        if not check_hashes or relative in verified:
            continue
        artifact = output_dir / relative
        if not artifact.is_file() or _sha256(artifact) != row["sha256"]:
            raise ValueError("active-cohort resume artifact failed hash verification")
        verified.add(relative)
    return rows


def materialize(patient=None, day=None, *, cohort_dir=COHORT, output_dir=OUT, size=16,
                geometry_size=16, transport_steps=240, library_size=1200, resume=True):
    if type(size) is not int or size != 16:
        raise ValueError("the active MRI overlay requires its canonical 16x16 grid")
    if type(geometry_size) is not int or geometry_size < 16 or geometry_size % 16:
        raise ValueError("native geometry must be at least 16 and divisible by 16")
    if day is not None and patient is None:
        raise ValueError("a day slice requires a patient")
    if patient is not None:
        _patient_id(patient)
    inputs = load_inputs(cohort_dir)
    records = [row for row in inputs["records"] if patient is None or row["synthetic_person_id"] == patient]
    if not records:
        raise ValueError("unknown active-cohort patient")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = _resume_rows(output_dir) if resume else []
    if rows and patient is not None:
        raise ValueError("patient slices require a separate empty output directory")
    if any(row.get("native_geometry_size", 16) != geometry_size for row in rows):
        raise ValueError("resume artifacts use a different native geometry size")
    completed = {row["patient"] for row in rows}
    journal = output_dir / "samples.jsonl"
    for index, record in enumerate(records):
        patient_id = record["synthetic_person_id"]
        if patient_id in completed:
            continue
        samples = build_patient(record, inputs, size=size, geometry_size=geometry_size,
                                transport_steps=transport_steps, library_size=library_size)
        if day is not None:
            samples = [sample for sample in samples if sample["day"] == day]
            if not samples:
                raise ValueError("unknown active-cohort day")
        new_rows = save_patient(samples, output_dir / "samples" / f"{patient_id}.npz", output_dir)
        rows.extend(new_rows)
        with journal.open("a", encoding="utf-8") as stream:
            for row in new_rows:
                stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        if (index + 1) % 50 == 0 or index + 1 == len(records):
            print(json.dumps({"patients_written": len({row["patient"] for row in rows}),
                              "patients_total": len(records), "samples_written": len(rows)}), flush=True)
    parameters = TransportParameters(voxel_size_um=VOXEL_SIZE_UM, steps=transport_steps)
    model = model_contract(parameters, library_size=library_size)
    model.update({
        "schema": "talos.active-mechanistic-spatial-model.v1",
        "source_mri": (f"native_{geometry_size}x{geometry_size}_tissue_fraction_renderer_512px_not_VAE"
                       if geometry_size > 16 else
                       "canonical_512px_timestamp_renderer_from_the_same_16x16_tissue_grid_not_VAE"),
        "spot_representation": "single_z_16x16_spots_not_a_measured_spatial_assay_or_3d_MRI",
        "native_geometry_size": [geometry_size, geometry_size],
        "geometry_pooling": "mean_cell_fractions_per_spot" if geometry_size > 16 else "none",
        "observation_model": "negative_binomial_with_variable_library_size_and_necrosis_linked_RNA_loss",
        "source_cohort_policy": "active_SYN_cohort_is_the_explicit_primary_input_no_cross_cohort_fallback",
        "geometry_priors": {
            "source": "native_cell_fraction_maps_with_original_patient_seed_and_FTV_growth",
            "geometry_seed": "SHA256(spatial-geometry|patient)_first_16_hexadecimal_digits",
            "tumour_and_necrosis": "mean_native_composition_fractions_per_spot",
            "ecm": "mean_native_fibroblast_fraction_per_spot",
            "vascular": "0.18_multiplied_by_mean_native_endothelial_fraction_per_spot",
            "rim": "(pooled_fibroblast+pooled_immune)*(1-pooled_tumour-pooled_necrotic)",
            "mri_intensity": "native_cell_fraction_weighted_tissue_signal_with_surrounding_tissue",
        },
    })
    model.pop("no_SYN_cohort_fallback", None)
    manifest = {
        "schema": COHORT_SCHEMA, "status": "complete_model_generated",
        "patients": len({row["patient"] for row in rows}), "samples": len(rows),
        "spots": sum(row["spots"] for row in rows), "genes": len(inputs["genes"]),
        "gene_panel": list(inputs["genes"]), "grid": [size, size],
        "files": len({row["artifact"] for row in rows}),
        "source_cohort": "experiments/synthetic-patient-cohort-1000",
        "source_sha256": inputs["source_sha256"], "source_cohort_modified": False,
        "source_mri_geometry_modified": False,
        "mri_renderer": "native_tissue_mri_png" if geometry_size > 16 else "timestamp_mri_png",
        "mri_render_size": [512, 512],
        "native_geometry_size": [geometry_size, geometry_size],
        "native_geometry": (f"{geometry_size}x{geometry_size}_native_tissue_mean_pooled_to_16x16_spots_not_VAE"
                            if geometry_size > 16 else "16x16_single_z_transport_not_VAE"),
        "geometry_pooling": "mean_cell_fractions_per_spot" if geometry_size > 16 else "none",
        "voxel_size_um": VOXEL_SIZE_UM, "reference": "Visium_Human_Breast_Cancer",
        "reference_role": "target_compartment_log2_prior_only",
        "expression_reference": "patient_synthetic_bulk_log2_ratio_to_cohort_median_0.001_pseudocount",
        "missing_bulk_genes": inputs["missing_bulk_genes"],
        "alpha_genome_available_patients": sum(row.get("molecular_features", {}).get("A_available") is True
                                               for row in records),
        "boltz_available_patients": sum(row.get("molecular_features", {}).get("B_available") is True
                                        for row in records),
        "alpha_genome_scalar_role": "provenance_only_scalar_has_no_signed_gene_linked_effect",
        "boltz_scalar_role": "provenance_only_scalar_is_not_a_declared_expression_hypothesis_or_binding_measurement",
        "alpha_genome_typed_effect_patients": sum(bool(row.get("molecular_features", {}).get(
            "A_signed_log2_effects")) for row in records),
        "boltz_declared_hypothesis_patients": sum(bool(row.get("molecular_features", {}).get(
            "B_expression_hypotheses")) for row in records),
        "accepted_regulatory_effects": "stored_per_timestamp_in_npz",
        "accepted_structural_hypotheses": "stored_per_timestamp_in_npz",
        "therapy_role": "same_day_synthetic_exposure_only_no_unobserved_PK_or_combination_inference",
        "observed": False, "observed_transcriptomes": 0, "observed_images": 0,
        "clinical_release": False, "synthetic": True, "physical_specimens_created": False,
        "complete_source_cohort": patient is None and day is None and len(rows) == inputs["manifest"]["timeline_rows"],
        "model": model,
    }
    _atomic_json(output_dir / "manifest.json", manifest)
    return manifest


def _patient_artifact(patient, output_dir=OUT):
    path = Path(output_dir) / "samples" / (_patient_id(patient) + ".npz")
    if not path.is_file():
        raise ValueError("active mechanistic spatial patient not found")
    return path


def spatial_index(output_dir=OUT):
    manifest = _json(Path(output_dir) / "manifest.json")
    # Full artifact hashes are checked by materialize/verify, not every UI poll.
    rows = _resume_rows(Path(output_dir), check_hashes=False)
    return {
        "patients": sorted({row["patient"] for row in rows}),
        "days": sorted({row["day"] for row in rows}), "genes": manifest["gene_panel"],
        "grid": manifest["grid"], "schema": manifest["schema"], "model": "transport_biochemistry_aware",
        "native_geometry_size": manifest.get("native_geometry_size", [16, 16]),
        "geometry_pooling": manifest.get("geometry_pooling", "none"),
        "source": "active_1000_patient_cohort", "observed": False, "clinical_release": False,
    }


def read_patient_timeline(patient, output_dir=OUT):
    with np.load(_patient_artifact(patient, output_dir), allow_pickle=False) as data:
        order = np.argsort(data["days"])
        return [{
            "patient": patient, "day": int(data["days"][index]), "date": str(data["dates"][index]),
            "ftv_cm3": float(data["ftv_cm3"][index]), "sample_id": str(data["sample_ids"][index]),
            "mri_render_sha256": str(data["mri_render_sha256"][index]),
            "native_geometry_size": int(data["native_geometry_size"][index]) if "native_geometry_size" in data else 16,
        } for index in order]


def read_sample(patient, day, output_dir=OUT):
    if isinstance(day, bool) or not isinstance(day, int) or not 0 <= day <= 10000:
        raise ValueError("invalid active-cohort spatial day")
    patient = _patient_id(patient)
    sample_id = patient + "-spatial-day-" + str(day) + "-spatial"
    with np.load(_patient_artifact(patient, output_dir), allow_pickle=False) as data:
        matches = np.flatnonzero(data["sample_ids"] == sample_id)
        if len(matches) != 1:
            raise ValueError("active mechanistic spatial timestamp not found")
        index = int(matches[0])
        # NpzFile decompresses on every __getitem__; materialize each array once.
        data = {name: data[name] for name in data.files}
        spots = []
        for spot_index in range(len(data["rows"])):
            spots.append({
                "spot_id": sample_id + f"-r{int(data['rows'][spot_index]):03d}c{int(data['columns'][spot_index]):03d}",
                "row": int(data["rows"][spot_index]), "column": int(data["columns"][spot_index]),
                "x": float(data["x"][index, spot_index]), "y": float(data["y"][index, spot_index]),
                "cell_type": str(data["cell_types"][index, spot_index]),
                "tissue_class": str(data["tissue_classes"][index, spot_index]),
                "counts": data["counts"][index, spot_index].tolist(),
                "oxygen": float(data["oxygen"][index, spot_index]),
                "drug": float(data["drug"][index, spot_index]),
                "tumour_fraction": float(data["tumour_fraction"][index, spot_index]),
                "necrotic_fraction": float(data["necrotic_fraction"][index, spot_index]),
                "hypoxia": float(data["hypoxia"][index, spot_index]),
                "library_size": int(data["library_size"][index, spot_index]),
            })
        return {
            "schema": str(data["schema"]), "sample_id": sample_id, "patient": patient, "day": day,
            "date": str(data["dates"][index]), "specimen": str(data["specimens"][index]),
            "genes": data["genes"].tolist(), "reference_genes": data["reference_genes"].tolist(),
            "expression_reference": str(data["expression_references"][index]),
            "ftv_cm3": float(data["ftv_cm3"][index]),
            "geometry_growth": float(data["geometry_growth"][index]),
            "mri_render_sha256": str(data["mri_render_sha256"][index]),
            "mri_source": str(data["mri_sources"][index]),
            "geometry_sha256": str(data["geometry_sha256"][index]),
            "transport_geometry_sha256": (str(data["transport_geometry_sha256"][index])
                                          if "transport_geometry_sha256" in data
                                          else str(data["geometry_sha256"][index])),
            "native_geometry_size": int(data["native_geometry_size"][index]) if "native_geometry_size" in data else 16,
            "mri_artifact": (f"mri/{patient}/day-{day}.png"
                             if "native_geometry_size" in data and int(data["native_geometry_size"][index]) > 16
                             else None),
            "transport": {"dt_s": float(data["transport_dt_seconds"][index]),
                          "steps": int(data["transport_steps"][index]),
                          "simulated_seconds": float(data["transport_simulated_seconds"][index])},
            "exposure": json.loads(str(data["exposure_json"][index])),
            "evidence_audit": json.loads(str(data["evidence_audit_json"][index])),
            "spots": spots, "observed": False, "clinical_release": False,
            "model_generated": True, "specimen_interpretation": "computational_specimen_no_physical_biospecimen",
        }


def verify(output_dir=OUT, *, compare_legacy=True, mri_checks=8, cohort_dir=COHORT,
           panel_path=PANEL, reference_path=REFERENCE, write_result=True):
    """Independently verify hashes, full timestamp coverage and legacy MRI alignment."""
    output_dir, cohort_dir = Path(output_dir), Path(cohort_dir)
    if type(mri_checks) is not int or mri_checks < 0:
        raise ValueError("MRI checks must be a nonnegative integer")
    manifest = _json(output_dir / "manifest.json")
    rows = _resume_rows(output_dir)
    source_paths = {
        "cohort.jsonl": cohort_dir / "cohort.jsonl", "rna.npz": cohort_dir / "rna.npz",
        "manifest.json": cohort_dir / "manifest.json", "target_panel.json": Path(panel_path),
        "spatial_priors.json": Path(reference_path),
    }
    grouped = {}
    for row in rows:
        grouped.setdefault(row["artifact"], []).append(row)
    if compare_legacy:
        from onkorag.workflows.spatial_transcriptomics import OUT as LEGACY_OUT
    identities, nonzero, total_counts = set(), 0, 0
    compared = accepted_regulatory = accepted_structural = 0
    for file_index, (artifact, artifact_rows) in enumerate(grouped.items()):
        with np.load(output_dir / artifact, allow_pickle=False) as source:
            data = {name: source[name] for name in source.files}
        legacy_data = None
        if compare_legacy:
            patients = {row["patient"] for row in artifact_rows}
            if len(patients) != 1:
                raise ValueError("an active-cohort artifact mixes patient identities")
            legacy_path = LEGACY_OUT / "samples" / (patients.pop() + ".npz")
            with np.load(legacy_path, allow_pickle=False) as source:
                legacy_data = {name: source[name] for name in (
                    "sample_ids", "patients", "days", "rows", "columns", "cell_types", "tissue_classes",
                )}
        for row in artifact_rows:
            identity = (row["patient"], row["day"])
            if identity in identities:
                raise ValueError("duplicate active-cohort sample")
            identities.add(identity)
            matches = np.flatnonzero(data["sample_ids"] == row["sample_id"])
            if len(matches) != 1:
                raise ValueError("active-cohort sample array linkage failed")
            index = int(matches[0])
            counts = data["counts"][index]
            if (not np.issubdtype(counts.dtype, np.integer) or not np.isfinite(counts).all()
                    or np.any(counts < 0) or counts.shape != (len(data["rows"]), len(data["genes"]))):
                raise ValueError("invalid active-cohort counts")
            nonzero += int(np.count_nonzero(counts))
            total_counts += int(counts.sum())
            accepted_regulatory += int(data["accepted_regulatory_effects"][index])
            accepted_structural += int(data["accepted_structural_hypotheses"][index])
            if (str(data["patients"][index]) != row["patient"] or int(data["days"][index]) != row["day"]
                    or str(data["geometry_sha256"][index]) != row["geometry_sha256"]
                    or str(data["mri_render_sha256"][index]) != row["mri_render_sha256"]):
                raise ValueError("timestamp or geometry hash linkage failed")
            native_size = int(data["native_geometry_size"][index]) if "native_geometry_size" in data else 16
            transport_hash = (str(data["transport_geometry_sha256"][index])
                              if "transport_geometry_sha256" in data else str(data["geometry_sha256"][index]))
            if (native_size != manifest.get("native_geometry_size", [16, 16])[0]
                    or transport_hash != row.get("transport_geometry_sha256", row["geometry_sha256"])):
                raise ValueError("native or transport geometry linkage failed")
            if compare_legacy:
                legacy_matches = np.flatnonzero(legacy_data["sample_ids"] == row["sample_id"])
                if len(legacy_matches) != 1:
                    raise ValueError("legacy timestamp array linkage failed")
                legacy_index = int(legacy_matches[0])
                if (str(legacy_data["patients"][legacy_index]) != row["patient"]
                        or int(legacy_data["days"][legacy_index]) != row["day"]):
                    raise ValueError("legacy timestamp identity changed")
                expected = list(zip(legacy_data["rows"].tolist(), legacy_data["columns"].tolist(),
                                    legacy_data["cell_types"][legacy_index].tolist(),
                                    legacy_data["tissue_classes"][legacy_index].tolist()))
                actual = list(zip(data["rows"].tolist(), data["columns"].tolist(),
                                  data["cell_types"][index].tolist(), data["tissue_classes"][index].tolist()))
                if actual != expected:
                    raise ValueError("new model changed the active MRI tissue geometry")
                compared += 1
                if compared <= mri_checks:
                    sample = read_sample(row["patient"], row["day"], output_dir)
                    legacy_preview = {"patient": row["patient"], "day": row["day"], "spots": [
                        {"row": row_value, "column": column, "tissue_class": tissue}
                        for row_value, column, _, tissue in expected
                    ]}
                    png = timestamp_mri_png(sample)
                    if (png != timestamp_mri_png(legacy_preview)
                            or hashlib.sha256(png).hexdigest() != row["mri_render_sha256"]):
                        raise ValueError("MRI bytes no longer match the canonical timestamp")
        if (file_index + 1) % 100 == 0 or file_index + 1 == len(grouped):
            print(json.dumps({"artifacts_verified": file_index + 1, "artifacts_total": len(grouped)}), flush=True)
    patient_count = len({row["patient"] for row in rows})
    if manifest["complete_source_cohort"] and (len(rows) != 4000 or len(identities) != 4000 or patient_count != 1000):
        raise ValueError("active cohort does not contain every patient timestamp")
    if manifest["samples"] != len(rows) or manifest["patients"] != patient_count:
        raise ValueError("active-cohort manifest totals do not match its journal")
    for name, expected in manifest["source_sha256"].items():
        if _sha256(source_paths[name]) != expected:
            raise ValueError("a source cohort or reference file changed")
    result = {
        "status": "passed", "patients": patient_count, "samples": len(rows),
        "timestamps_unique": len(identities), "files": len(grouped),
        "sha256_verified": True, "legacy_geometry_samples_compared": compared,
        "mri_byte_comparisons": min(compared, mri_checks), "source_cohort_unmodified": True,
        "nonzero_counts": nonzero, "total_counts": total_counts,
        "accepted_regulatory_effects": accepted_regulatory,
        "accepted_structural_hypotheses": accepted_structural,
        "observed_transcriptomes": 0, "clinical_release": False,
    }
    if write_result:
        _atomic_json(output_dir / "verification.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patient")
    parser.add_argument("--day", type=int)
    parser.add_argument("--cohort", type=Path, default=COHORT)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--size", type=int, default=16)
    parser.add_argument("--geometry-size", type=int, default=16)
    parser.add_argument("--transport-steps", type=int, default=240)
    parser.add_argument("--library-size", type=int, default=1200)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--skip-legacy-comparison", action="store_true")
    args = parser.parse_args()
    if args.verify:
        result = verify(args.output, compare_legacy=not args.skip_legacy_comparison)
    else:
        result = materialize(args.patient, args.day, cohort_dir=args.cohort, output_dir=args.output,
                             size=args.size, geometry_size=args.geometry_size,
                             transport_steps=args.transport_steps, library_size=args.library_size)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
