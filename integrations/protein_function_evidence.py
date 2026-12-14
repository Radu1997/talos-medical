"""Audited structure evidence and fail-closed molecular-function gates.

CIF sequences and coordinates can support a reference evidence explorer. They do
not establish a patient's isoform, protein abundance, molecular activity, cell
behavior, or tissue effect. No provider, fold, training, or assay call is made.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path, PurePosixPath

import numpy as np

from onkorag.data.spatial_mri.contract import ContractError, sha256_json
from onkorag.integrations.spatial_proteome import structure_features, structure_qc
from onkorag.workflows.spatial_mri import sha256_file

SCHEMA = "talos.protein-function-evidence.v1"
MODES = {
    "evidence_explorer", "assumed_scenario", "assay_calibrated_component",
    "validated_tissue_prediction", "patient_specific_mri_prediction",
}


def _json(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ContractError("invalid_evidence_document", str(path))
    return value


def _safe_relative(value):
    if not isinstance(value, str) or not value.strip():
        raise ContractError("invalid_structure_path")
    path = PurePosixPath(value.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ContractError("unsafe_structure_path", value)
    return path


def _sequence(block):
    rows = block.find("_entity_poly_seq.", ["entity_id", "num", "mon_id"])
    try:
        import gemmi
        residues = sorted(((int(row[0]), int(row[1]), str(row[2])) for row in rows),
                          key=lambda row: (row[0], row[1]))
        return {
            str(entity): "".join(
                gemmi.find_tabulated_residue(name).one_letter_code.upper() or "X"
                for row_entity, _, name in residues if row_entity == entity
            )
            for entity in sorted({row[0] for row in residues})
        }
    except (ValueError, TypeError) as error:
        raise ContractError("invalid_cif_sequence") from error


def _file_receipt(path, relative):
    if not path.is_file():
        return {"status": "missing", "relative": relative, "sha256": None, "bytes": None}
    return {"status": "present", "relative": relative,
            "sha256": sha256_file(path), "bytes": path.stat().st_size}


def _npz_receipt(path, relative):
    result = _file_receipt(path, relative)
    if result["status"] == "missing":
        result["arrays"] = []
        return result
    arrays = []
    try:
        with np.load(path, allow_pickle=False) as data:
            for key in data.files:
                try:
                    value = data[key]
                    arrays.append({"name": key, "shape": list(value.shape), "dtype": str(value.dtype)})
                except ValueError:
                    arrays.append({"name": key, "status": "not_deserialized_object_array"})
    except (ValueError, OSError) as error:
        raise ContractError("invalid_structure_array", relative) from error
    result["arrays"] = arrays
    return result


def inspect_structure(path, declared, *, root, expected_sequence=None, expected_chains=None):
    """Parse actual CIF contents and return a public ledger plus private geometry."""
    try:
        import gemmi
    except ImportError as error:
        raise ContractError("structure_parser_unavailable", "gemmi is required") from error
    path = Path(path)
    root = Path(root)
    relative = path.relative_to(root).as_posix()
    receipt = _file_receipt(path, relative)
    document = gemmi.cif.read_file(str(path))
    block = document.sole_block()
    entity_sequences = _sequence(block)
    structure = gemmi.read_structure(str(path))
    structure.setup_entities()
    if len(structure) != 1:
        raise ContractError("multiple_structure_models_require_explicit_selection")
    chains, coordinates, residue_numbers, residue_names, chain_ids, confidence = [], [], [], [], [], []
    observed_sequences = {}
    for chain in structure[0]:
        polymer = chain.get_polymer()
        observed = polymer.make_one_letter_sequence()
        observed_sequences[chain.name] = observed
        chain_residues = []
        for residue in polymer:
            atom = residue.find_atom("CA", "*")
            if atom is None:
                continue
            coordinates.append([atom.pos.x, atom.pos.y, atom.pos.z])
            residue_numbers.append(int(residue.seqid.num))
            residue_names.append(str(residue.name))
            chain_ids.append(chain.name)
            confidence.append(float(atom.b_iso))
            chain_residues.append(int(residue.seqid.num))
        chains.append({"chain": chain.name, "represented_polymer_residues": len(polymer),
                       "ca_residues": len(chain_residues),
                       "residue_number_min": min(chain_residues) if chain_residues else None,
                       "residue_number_max": max(chain_residues) if chain_residues else None,
                       "observed_sequence_sha256": hashlib.sha256(observed.encode("ascii")).hexdigest()})
    coords = np.asarray(coordinates, dtype=np.float64).reshape(-1, 3)
    if not coords.size or not np.isfinite(coords).all():
        raise ContractError("invalid_structure_coordinates", relative)
    observed_sequence = "".join(observed_sequences[chain["chain"]] for chain in chains)
    entity_sequence = "".join(entity_sequences[key] for key in sorted(entity_sequences))
    expected = expected_sequence or observed_sequence
    chain_names = [chain["chain"] for chain in chains]
    qc = structure_qc({
        "output_sequence": observed_sequence, "represented_residues": residue_numbers,
        "chains": chain_names, "ca_coordinates": coords, "mean_plddt": float(np.mean(confidence)),
        "missing_domains": [], "origin": "predicted",
    }, expected_sequence=expected, expected_chains=expected_chains or chain_names)
    if observed_sequence != entity_sequence:
        qc["reasons"].append("entity_observed_sequence_mismatch")
        qc["qc_pass"] = False
    job_id = declared.get("job_id")
    run_root = path.parents[2]
    processed = run_root / "processed/manifest.json"
    context_document = _json(processed) if processed.is_file() else {}
    record = (context_document.get("records") or [{}])[0]
    record_chains = record.get("chains") or []
    msa_ids = [chain.get("msa_id") for chain in record_chains]
    hparams = next(iter(sorted((run_root / "lightning_logs").glob("version_*/hparams.yaml"))), None)
    stem = path.stem
    siblings = {
        "confidence": _file_receipt(path.with_name(f"confidence_{stem}.json"),
                                    path.with_name(f"confidence_{stem}.json").relative_to(root).as_posix()),
        "pae": _npz_receipt(path.with_name(f"pae_{stem}.npz"),
                            path.with_name(f"pae_{stem}.npz").relative_to(root).as_posix()),
        "plddt": _npz_receipt(path.with_name(f"plddt_{stem}.npz"),
                              path.with_name(f"plddt_{stem}.npz").relative_to(root).as_posix()),
        "processed_manifest": _file_receipt(processed, processed.relative_to(root).as_posix()),
        "hyperparameters": _file_receipt(hparams, hparams.relative_to(root).as_posix()) if hparams else {
            "status": "missing", "relative": None, "sha256": None, "bytes": None},
    }
    confidence_summary = None
    confidence_path = path.with_name(f"confidence_{stem}.json")
    if confidence_path.is_file():
        confidence_summary = _json(confidence_path)
    context = {
        "chains": record_chains, "represented_chain_ids": chain_names,
        "stoichiometry": {name: chain_names.count(name) for name in sorted(set(chain_names))},
        "ligands": None, "cofactors": None, "ptms": None,
        "templates": record.get("templates"), "msa_ids": msa_ids,
        "msa_status": "unavailable" if not msa_ids or all(value in (-1, None) for value in msa_ids) else "present_unvalidated",
        "checkpoint": None, "checkpoint_status": "unknown",
        "inference_hparams_sha256": siblings["hyperparameters"]["sha256"],
        "exact_context_qualified": False,
        "unknown_context_fields": ["ligands", "cofactors", "ptms", "checkpoint", "isoform"],
    }
    index_length = declared.get("length")
    warnings = []
    if index_length != len(observed_sequence):
        warnings.append("index_length_disagrees_with_actual_cif_sequence")
    if declared.get("mutation") is None:
        warnings.append("null_mutation_label_does_not_establish_wild_type")
    coordinate_hash = hashlib.sha256(np.ascontiguousarray(coords, dtype="<f8").tobytes()).hexdigest()
    ledger = {
        "schema_version": SCHEMA, "job_id": job_id, "gene": declared.get("gene"),
        "uniprot_declared": declared.get("uniprot"), "source": receipt,
        "coordinate_sha256": coordinate_hash, "coordinate_units": "angstrom",
        "sequence_sha256": hashlib.sha256(observed_sequence.encode("ascii")).hexdigest(),
        "entity_sequence_sha256": hashlib.sha256(entity_sequence.encode("ascii")).hexdigest(),
        "sequence_length": len(observed_sequence), "index_length": index_length,
        "index_length_mismatch": index_length != len(observed_sequence),
        "mutation_label": declared.get("mutation"), "wild_type_status": "unknown",
        "isoform_status": "not_independently_verified",
        "chains": chains, "represented_domains": "not_independently_annotated",
        "residue_coverage": qc["residue_coverage"], "full_length_relative_to_cif_entity": qc["full_length"],
        "qc": qc, "qc_scope": "sequence_mapping_CA_geometry_only_not_full_atomistic_chemical_validation",
        "context": context, "evidence_files": siblings,
        "confidence": {"ca_b_factor_mean": float(np.mean(confidence)), "summary": confidence_summary,
                       "semantics": "prediction_confidence_only_not_activity_abundance_or_physical_occupancy"},
        "geometry_features": structure_features({
            "represented_residues": residue_numbers, "chains": chain_names,
            "ligands": [], "mean_plddt": float(np.mean(confidence)),
            "pae_sha256": siblings["pae"]["sha256"],
        }),
        "status": "reference_view_eligible" if qc["qc_pass"] else "excluded_qc_failed",
        "warnings": warnings,
        "functional_calibration_status": "blocked_no_qualified_assay",
        "patient_genotype_verified": False, "protein_presence": "unknown",
        "physical_equilibrium_ensemble": False, "clinical_release": False,
    }
    geometry = {
        "ca_coordinates": coords, "residue_numbers": np.asarray(residue_numbers, dtype=np.int32),
        "residue_names": np.asarray(residue_names), "chain_ids": np.asarray(chain_ids),
        "plddt": np.asarray(confidence, dtype=np.float64), "sequence": observed_sequence,
    }
    return ledger, geometry


def geometric_descriptors(geometry, residue_indices=None):
    """Compute rigid-motion-invariant CA descriptors, never functional effects."""
    coords = np.asarray(geometry["ca_coordinates"], dtype=np.float64)
    if coords.ndim != 2 or coords.shape[1] != 3 or len(coords) < 1 or not np.isfinite(coords).all():
        raise ContractError("invalid_structure_coordinates")
    distances = np.linalg.norm(coords[:, None, :] - coords[None, :, :], axis=-1)
    np.fill_diagonal(distances, np.inf)
    indices = list(range(len(coords))) if residue_indices is None else list(residue_indices)
    numbers = geometry.get("residue_numbers", np.arange(1, len(coords) + 1))
    if any(isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(coords) for index in indices):
        raise ContractError("invalid_residue_index")
    centered = coords - coords.mean(axis=0)
    return {
        "feature_units": {"coordinates": "angstrom", "neighbours": "count"},
        "coordinate_frame_invariant": True,
        "radius_of_gyration_angstrom": float(np.sqrt(np.mean(np.sum(centered**2, axis=1)))),
        "maximum_ca_distance_angstrom": float(np.max(distances[np.isfinite(distances)])) if len(coords) > 1 else 0.0,
        "per_residue": [{
            "residue_number": int(numbers[index]),
            "neighbours_6a": int(np.sum(distances[index] <= 6.0)),
            "neighbours_8a": int(np.sum(distances[index] <= 8.0)),
            "neighbours_10a": int(np.sum(distances[index] <= 10.0)),
            "distance_from_centroid_angstrom": float(np.linalg.norm(centered[index])),
        } for index in indices],
        "plddt_used_as_functional_effect": False,
        "activity": None, "abundance": None, "tissue_effect": None,
        "clinical_release": False,
    }


def audit_index(root, *, gene="ERBB2", index_relative="experiments/protein-structures/index.json"):
    """Audit the complete index, parsing only the selected target's structures."""
    root = Path(root)
    index_path = root / index_relative
    document = _json(index_path)
    entries, geometry = [], {}
    for declared in document.get("structures", []):
        relative = _safe_relative(declared.get("cif"))
        path = root / relative
        base = {"job_id": declared.get("job_id"), "gene": declared.get("gene"),
                "cif": relative.as_posix(), "file_present": path.is_file()}
        if not path.is_file():
            entries.append({**base, "status": "missing", "cif_sha256": None})
            continue
        if declared.get("gene") != gene:
            entries.append({**base, "status": "excluded_non_target", "cif_sha256": sha256_file(path)})
            continue
        ledger, parsed = inspect_structure(path, declared, root=root)
        entries.append(ledger)
        geometry[ledger["job_id"]] = parsed
    targets = [row for row in entries if row["gene"] == gene and row.get("sequence_sha256")]
    if targets:
        reference = next(job for job in geometry if geometry[job]["sequence"] == geometry[targets[0]["job_id"]]["sequence"])
        reference_sequence = geometry[reference]["sequence"]
        for row in targets:
            sequence = geometry[row["job_id"]]["sequence"]
            row["sequence_comparison"] = {
                "reference_job_id": reference, "reference_is_not_wild_type_assignment": True,
                "different_residues": [
                    {"position_1_based": index + 1, "reference_aa": reference_sequence[index], "candidate_aa": value}
                    for index, value in enumerate(sequence)
                    if index < len(reference_sequence) and value != reference_sequence[index]
                ] if len(sequence) == len(reference_sequence) else None,
                "length_difference": len(sequence) - len(reference_sequence),
            }
    coordinate_groups = {}
    for row in targets:
        coordinate_groups.setdefault(row["coordinate_sha256"], []).append(row["job_id"])
    duplicate_groups = [sorted(jobs) for jobs in coordinate_groups.values() if len(jobs) > 1]
    eligible = [row["job_id"] for row in targets if row["status"] == "reference_view_eligible"]
    return {
        "schema_version": SCHEMA, "target_gene": gene,
        "source_index": _file_receipt(index_path, index_relative),
        "index_entries": len(entries), "target_entries": len(targets),
        "missing_entries": sum(row["status"] == "missing" for row in entries),
        "excluded_non_target_entries": sum(row["status"] == "excluded_non_target" for row in entries),
        "reference_view_eligible_job_ids": eligible,
        "selected_for_display": eligible[:1], "selection_rule": "first_index_order_not_biological_ranking",
        "exact_duplicate_coordinate_groups": duplicate_groups,
        "distinct_coordinate_count": len(coordinate_groups),
        "independence_status": "distinct_model_runs_not_a_physical_equilibrium_ensemble_or_calibrated_posterior",
        "null_mutation_labels_assign_wild_type": False,
        "entries": entries, "functional_calibration_status": "blocked_no_qualified_assay",
        "eligible_for_training": False, "clinical_release": False,
    }, geometry


def functional_mode_gate(mode, *, structure_audit=None, assay_records=(), endpoint=None,
                         cell_context=None, tissue_validation=None, patient_mri_validation=None):
    """Separate display/scenario permission from biological promotion gates."""
    if mode not in MODES:
        raise ContractError("unsupported_protein_tissue_mode")
    eligible_structures = bool((structure_audit or {}).get("reference_view_eligible_job_ids"))
    if mode == "evidence_explorer":
        return {"enabled": eligible_structures, "mode": mode,
                "reason": None if eligible_structures else "no_qualified_local_structure",
                "functional_effect": None, "clinical_release": False}
    if mode == "assumed_scenario":
        return {"enabled": True, "mode": mode, "reason": None,
                "functional_effect": "authored_assumption_only", "clinical_release": False}
    if mode == "assay_calibrated_component":
        qualified = [row for row in assay_records if row.get("status") == "qualified"
                     and row.get("endpoint") == endpoint and row.get("cell_context") == cell_context
                     and row.get("held_out_evaluation") == "passed"
                     and row.get("sequence_context_exact") is True]
        return {"enabled": bool(qualified), "mode": mode,
                "reason": None if qualified else "no_compatible_held_out_assay",
                "qualified_assay_count": len(qualified), "clinical_release": False}
    evidence = tissue_validation if mode == "validated_tissue_prediction" else patient_mri_validation
    passed = isinstance(evidence, dict) and evidence.get("status") == "passed"
    return {"enabled": passed, "mode": mode, "reason": None if passed else "biological_validation_not_run",
            "clinical_release": False}


def region_protein_links(st_output, audit, geometry, *, gene="ERBB2"):
    """Join synthetic RNA regions to reference structures without patient claims."""
    from onkorag.workflows.ispy1_synthetic_st import verify_export

    st_output = Path(st_output)
    verification = verify_export(st_output, root=st_output.parents[2])
    manifest = _json(st_output / "manifest.json")
    if gene not in manifest["genes"]:
        raise ContractError("gene_absent_from_synthetic_panel", gene)
    with np.load(st_output / "spatial-counts.npz", allow_pickle=False) as data:
        gene_index = list(data["genes"]).index(gene)
        selected = ((data["tumour_fraction"] >= 0.5) & (data["counts"][:, gene_index] > 0)
                    & data["tissue_support"].astype(bool))
        if not np.any(selected):
            raise ContractError("no_synthetic_region_for_gene", gene)
        links = [{
            "spot_id": f"synthetic-spot-{index:06d}", "origin": "synthetic",
            "voxel_ijk": data["voxel_ijk"][index].tolist(),
            "world_ras_mm": data["world_ras_mm"][index].tolist(),
            "synthetic_gene_count": int(data["counts"][index, gene_index]),
            "observed": False,
        } for index in np.flatnonzero(selected)]
    eligible = audit.get("reference_view_eligible_job_ids", [])
    return {
        "schema_version": SCHEMA, "case_id": manifest["case_id"], "gene": gene,
        "linkage_origin": "reference_transfer_synthetic_rna_region_to_cached_predicted_structure",
        "st_artifact_sha256": manifest["artifact_sha256"],
        "source_mri_sha256": manifest["source_mri"]["sha256"],
        "source_mask_sha256": manifest["source_mask"]["sha256"],
        "st_reimport_verified": verification["status"] == "verified",
        "selected_spots": len(links), "selection": "synthetic_tumour_fraction_at_least_0.5_and_positive_synthetic_gene_count",
        "links": links, "structure_job_ids": eligible,
        "structure_selection": "all_eligible_candidates_no_biological_winner",
        "patient_genotype_verified": False,
        "protein_presence": "inferred_from_synthetic_rna" if links else "unknown",
        "measured_patient_protein": False, "protein_abundance": None,
        "functional_effect": None, "cell_rate_effect": None, "tissue_effect": None,
        "unknown_arrows": ["structure_to_molecular_function", "molecular_function_to_cell_rate",
                           "cell_rate_to_validated_tissue_state"],
        "calibration_status": "blocked_no_qualified_assay",
        "clinical_release": False,
    }
