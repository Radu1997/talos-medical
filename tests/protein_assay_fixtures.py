"""Authored synthetic numerical fixtures; never real assay evidence."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from onkorag.data.protein_assays.phosphorylation_contract import (
    OBSERVATION_SCHEMA, Q2_PROFILE, RELEASE_SCHEMA,
)


def _digest(payload):
    return hashlib.sha256(payload).hexdigest()


def base_release(*, batches=3, origins="synthetic"):
    purpose = "software_fixture" if origins == "synthetic" else "real_measurement_qualification"
    contexts = []
    for clone, role in (("V777L", "v777l_target"), ("WT1", "targeted_wt_control"), ("WT2", "targeted_wt_control")):
        contexts.append({
            "cell_context_id": f"ctx-{clone}", "clone_id": clone, "clone_role": role,
            "identity_status": "declared", "identity_evidence_ids": [f"identity-{clone}"],
            "parental_line": "MCF-10A", "expression_context": "endogenous_not_cdna_overexpression",
            "PIK3CA_allele_state": "wild-type no engineered E545K", "zygosity": "heterozygous" if role == "v777l_target" else "wild-type",
            "culture_dimension": "2D", "treatment_status": "untreated", "egf_value": 0.2,
            "egf_unit": "ng/mL", "full_sequence_status": "incomplete",
            "structure_context_status": "not_exactly_attributed",
        })
    source_hashes = {name: _digest(name.encode()) for name in ("native-image", "raw-densitometry", "densitometry-settings")}
    return {
        "schema_version": RELEASE_SCHEMA, "release_id": "authored-numerical-fixture",
        "use_profile": Q2_PROFILE, "execution_purpose": purpose, "clinical_release": False,
        "expected_context": {"time_hours": 48.0, "egf_value": 0.2, "egf_unit": "ng/mL", "treatment_status": "untreated"},
        "contexts": contexts,
        "source_files": [
            {"source_file_id": "native-image", "relative_path": "native-image.bin", "sha256": source_hashes["native-image"],
             "origin": origins, "kind": "native_image", "processed_from": []},
            {"source_file_id": "raw-densitometry", "relative_path": "raw-densitometry.csv", "sha256": source_hashes["raw-densitometry"],
             "origin": origins, "kind": "raw_densitometry", "processed_from": ["native-image", "densitometry-settings"]},
            {"source_file_id": "densitometry-settings", "relative_path": "densitometry-settings.json", "sha256": source_hashes["densitometry-settings"],
             "origin": origins, "kind": "densitometry_settings", "processed_from": ["native-image"],
             "reviewer_receipt": "fixture-reviewer", "settings": {"roi_rule": "prespecified_rectangle"}},
        ],
        "rights_receipts": [{
            "rights_receipt_id": "rights-fixture", "source_file_ids": list(source_hashes),
            "storage": "permitted", "processing": "permitted", "derivative_model_training": "unknown",
            "permission_evidence": "fixture-scoped-processing-permission",
            "publication_readability_implies_permission": False,
        }],
        "detector_calibrations": [
            {"calibration_id": "cal-p", "analyte": "pHER2_Y1248", "input_units": "instrument_unit",
             "output_units": "common_unit", "scale_factor": 1.0, "response_group": "common-ph-1",
             "evidence_id": "calibration-evidence-p", "valid_cross_exposure": True},
            {"calibration_id": "cal-h", "analyte": "total_HER2", "input_units": "instrument_unit",
             "output_units": "common_unit", "scale_factor": 1.0, "response_group": "common-ph-1",
             "evidence_id": "calibration-evidence-h", "valid_cross_exposure": True},
        ],
        "normalization": {
            "endpoint": "relative_pHER2_Y1248_over_total_HER2", "log_base": "natural",
            "ratio_interpretation": "assay_relative_not_site_occupancy",
            "loading_control_application": "applied_once", "qc_frozen_before_target_effects": True,
            "strategy": "shared_geometric_mean", "reference_groups": [],
        },
        "repeatability": {
            "minimum_independent_batches": 3, "minimum_independent_cultures": 3,
            "minimum_technical_pairs_per_culture": 2,
            "rationale": "Authored prospective starting rule for this fixture, not a universal threshold.",
        },
    }


def make_fixture(*, batches=3, technical=2, origins="synthetic", target_ratio=2.0):
    release = base_release(batches=batches, origins=origins)
    rows = []
    source_hash = next(row["sha256"] for row in release["source_files"] if row["source_file_id"] == "raw-densitometry")
    for batch_index in range(batches):
        batch = f"batch-{batch_index + 1}"
        for clone, role in (("V777L", "v777l_target"), ("WT1", "targeted_wt_control"), ("WT2", "targeted_wt_control")):
            biological = f"br-{clone}-{batch}"
            culture = f"culture-{clone}-{batch}"
            lysate = f"lysate-{clone}-{batch}"
            for tech_index in range(technical):
                tech = f"view-{tech_index + 1}"
                p_id, h_id = f"p-{clone}-{batch}-{tech}", f"h-{clone}-{batch}-{tech}"
                multiplier = 1.0 + 0.01 * tech_index
                p_signal = (100.0 * target_ratio if role == "v777l_target" else 100.0) * multiplier
                h_signal = 100.0 * multiplier
                pair = {"pHER2_Y1248": p_id, "total_HER2": h_id}
                for analyte, observation_id, signal in (("pHER2_Y1248", p_id, p_signal), ("total_HER2", h_id, h_signal)):
                    area = 10.0
                    background = 2.0
                    rows.append({
                        "schema_version": OBSERVATION_SCHEMA, "observation_id": observation_id,
                        "source_file_id": "raw-densitometry", "source_sha256": source_hash,
                        "source_row_id": f"raw-row-{observation_id}", "release_id": release["release_id"],
                        "rights_receipt_id": "rights-fixture", "use_profile": Q2_PROFILE,
                        "cell_context_id": f"ctx-{clone}", "clone_id": clone, "clone_role": role,
                        "identity_evidence_ids": [f"identity-{clone}"], "biological_batch_id": batch,
                        "independent_culture_id": culture, "biological_replicate_id": biological,
                        "technical_replicate_id": tech, "lysate_id": lysate, "aliquot_id": f"aliquot-{clone}-{batch}",
                        "plate_id": f"plate-{batch}", "well_id": f"well-{clone}-{batch}",
                        "time_hours": 48.0, "time_zero_definition": "addition of EGF-containing assay medium",
                        "egf_value": 0.2, "egf_unit": "ng/mL", "treatment_status": "untreated",
                        "image_id": f"image-{observation_id}", "blot_id": f"blot-{clone}-{batch}",
                        "membrane_id": f"membrane-{clone}-{batch}", "lane_id": f"lane-{clone}-{batch}",
                        "exposure_id": f"exposure-{observation_id}", "roi_id": f"roi-{observation_id}",
                        "analyte": analyte, "antibody_id": f"antibody-{analyte}",
                        "catalog": "06-229" if analyte == "pHER2_Y1248" else "2242",
                        "lot_status": "reported", "lot_value": "fixture-lot",
                        "phosphosite": "Y1248" if analyte == "pHER2_Y1248" else "not_applicable",
                        "raw_integrated_signal": signal + area * background, "background_value": background,
                        "background_formula": "per_pixel", "roi_area": area, "corrected_signal": signal,
                        "intensity_units": "instrument_unit", "detector_calibration_id": "cal-p" if analyte == "pHER2_Y1248" else "cal-h",
                        "linearity_status": "within_validated_linear_range", "saturation_status": "not_saturated",
                        "quantification_status": "quantifiable", "lod/loq_evidence_id": "fixture-loq-evidence",
                        "paired_lysate_analyte_ids": pair, "loading_control_id": "fixture-loading-control",
                        "loading_control_value": 100.0, "loading_normalized_signal": signal / 100.0,
                        "normalization_group_id": "fixture-normalization-group", "control_observation_ids": [],
                        "inclusion_status": "included", "exclusion_reason": "", "reviewer_receipt": "fixture-reviewer",
                        "origin": origins, "processed_from": ["raw-densitometry"], "clinical_release": False,
                    })
            if role == "v777l_target":
                release["normalization"]["reference_groups"].append({
                    "reference_group_id": f"reference-{batch}", "target_biological_replicate_id": biological,
                    "control_biological_replicate_ids": [f"br-WT1-{batch}", f"br-WT2-{batch}"],
                })
    target_rows = {row["biological_replicate_id"]: row for row in rows if row["analyte"] == "pHER2_Y1248"}
    for group in release["normalization"]["reference_groups"]:
        target = target_rows[group["target_biological_replicate_id"]]
        for row in rows:
            if row["biological_replicate_id"] != group["target_biological_replicate_id"] or row["analyte"] != "pHER2_Y1248":
                continue
            row["control_observation_ids"] = [
                f"p-{clone}-{target['biological_batch_id']}-{row['technical_replicate_id']}"
                for clone in ("WT1", "WT2")
            ]
    return release, rows


def as_measured(release, rows):
    release, rows = copy.deepcopy(release), copy.deepcopy(rows)
    release["execution_purpose"] = "real_measurement_qualification"
    for source in release["source_files"]:
        source["origin"] = "measured"
    for row in rows:
        row["origin"] = "measured"
    return release, rows


def materialize_fixture(directory):
    """Write clearly synthetic fixture sources to a temporary test directory."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    release, rows = make_fixture()
    payloads = {
        "native-image.bin": b"AUTHORED SYNTHETIC NUMERICAL FIXTURE - NOT AN IMAGE OR REAL ASSAY\n",
        "raw-densitometry.csv": b"source_row_id,description\nfixture,numeric software fixture only\n",
        "densitometry-settings.json": b'{"settings_id":"synthetic-fixture","reviewer_receipt":"fixture-reviewer"}\n',
    }
    for source in release["source_files"]:
        payload = payloads[source["relative_path"]]
        (directory / source["relative_path"]).write_bytes(payload)
        source["sha256"] = _digest(payload)
    source_hash = next(row["sha256"] for row in release["source_files"] if row["source_file_id"] == "raw-densitometry")
    for row in rows:
        row["source_sha256"] = source_hash
    observation_path = directory / "observations.json"
    observation_path.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    release_path = directory / "release.json"
    release_path.write_text(json.dumps(release, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return release_path, observation_path, release, rows
