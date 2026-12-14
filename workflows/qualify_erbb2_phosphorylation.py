"""Offline Q2 measurement preparation/qualification and deterministic replay.

With no acquisition release, only a software-preparation/blocker report is
written. No observation table or scientific summary is fabricated. Real Q2 still
requires explicitly permitted, traceable primary observations. No fitting,
training, folding, GPU, patient, deployment, or clinical operation is performed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

from onkorag.data.protein_assays.phosphorylation_contract import (
    ENDPOINT, MEASUREMENT_SCHEMA, Q2_PROFILE, RELEASE_SCHEMA,
    dependency_identity, parse_observations, read_observation_document, validate_release,
)
from onkorag.data.spatial_mri.contract import ContractError, canonical_json, sha256_json
from onkorag.evaluation.phosphorylation_measurement import evaluate_measurements
from onkorag.workflows.spatial_mri import (
    dependency_receipt, export_artifact, reimport_artifact, sha256_file,
)

ROOT = Path(__file__).resolve().parents[3]
CURRENT_PACKAGE = Path("experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1")
OUTPUT_PACKAGE = Path("experiments/protein-tissue-assays/zabransky-2015-erbb2-q2")
PREPARATION_SCHEMA = "talos.erbb2-phosphorylation.preparation.v2"
FIXTURE_TIME = "2026-12-14T00:00:00Z"
CODE_FILES = (
    "data/protein_assays/phosphorylation_contract.py",
    "evaluation/phosphorylation_measurement.py",
    "workflows/qualify_erbb2_phosphorylation.py",
)


def _json(path):
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ContractError("invalid_json_object", str(path))
    return value


def _json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def _atomic_write_once(path, payload):
    path = Path(path)
    if path.exists():
        if path.read_bytes() != payload:
            raise ContractError("artifact_already_exists", path.name)
        return "resumed"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        temporary.write_bytes(payload)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return "completed"


def _implementation_hashes(root):
    package = Path(root) / "src/onkorag"
    return {name: sha256_file(package / name) for name in CODE_FILES}


def _protected_inputs(package):
    result = {}
    for path in sorted(Path(package).rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        result[path.relative_to(package).as_posix()] = {
            "sha256": sha256_file(path), "bytes": path.stat().st_size,
        }
    return result


def _historical_inputs(root):
    """Read-only hash coverage for Q0/Q1's M0/M1/ST dependencies, excluding receipts."""
    root = Path(root).resolve()
    directories = (
        root / CURRENT_PACKAGE,
        root / "experiments/protein-tissue-bridge/ISPY1_1002/9c8df1cf77732b7ef0796a18",
        root / "experiments/ispy1-spatial-mri/ISPY1_1002",
    )
    paths = set()
    for directory in directories:
        for path in directory.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc" and path.name != "validation-receipt.json":
                paths.add(path)
    historical_code = (
        "integrations/protein_function_evidence.py", "model/protein_tissue_bridge.py",
        "model/protein_tissue_uncertainty.py", "rendering/protein_tissue_view.py",
        "workflows/protein_tissue_bridge.py", "workflows/ispy1_synthetic_st.py",
    )
    paths.update(root / "src/onkorag" / name for name in historical_code)
    paths.update(root / name for name in (
        "data/ispy1-tumor-seg/NIfTI-Files/images_bias-corrected_nifti/ISPY1_1002/ISPY1_1002_DCE_0001_N3.nii.gz",
        "data/ispy1-tumor-seg/NIfTI-Files/masks_stv_manual/ISPY1_1002.nii.gz",
        "experiments/protein-tissue-bridge/scenario.json", "experiments/protein-structures/index.json",
    ))
    return {
        path.relative_to(root).as_posix(): {"sha256": sha256_file(path), "bytes": path.stat().st_size}
        for path in sorted(paths)
    }


def _legacy_blockers(workspace, package):
    path = Path(package) / "q2_readiness_preflight.py"
    spec = importlib.util.spec_from_file_location("talos_legacy_q2_preflight_for_preparation", path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    try:
        spec.loader.exec_module(module)
        return module.current_package_blockers(Path(package))
    finally:
        sys.path.pop(0)


def _current_v2_blockers():
    """Purpose-specific blockers; no Q3 linkage or training-rights requirement."""
    rows = (
        ("completed_acquisition_receipt_missing",
         "No completed acquisition release was supplied for molecular measurement qualification.",
         "Supply a completed immutable release with hash-bound primary evidence."),
        ("measurement_processing_rights_unresolved",
         "Storage/processing permission for the acquired primary artifacts is unresolved.",
         "Document storage and processing permission for every acquired artifact; training permission is a separate later gate."),
        ("declared_material_context_release_missing",
         "No acquisition release supplies declared target/control material identity, context, and identity evidence.",
         "Supply declared clone/context records and evidence; exact full-sequence attribution remains a separate claim gate."),
        ("raw_molecular_replicates_unavailable",
         "Traceable replicate pY1248 and total-HER2 primary observations are unavailable.",
         "Supply native images, unedited densitometry, independent cultures, nested technical observations, and actual molecular harvest times."),
        ("molecular_pairing_and_quantitative_qc_unavailable",
         "Explicit lysate/aliquot pairing, matched controls, calibration, and quantitative QC evidence are unavailable.",
         "Supply reciprocal analyte maps, predefined controls, response calibration, linearity, saturation, LOQ, background, and loading-control records."),
        ("biological_repeatability_evidence_unavailable",
         "No acquired independent biological batches establish the declared repeatability rule.",
         "Supply enough independent biological batches/cultures under a frozen repeatability rule; technical views cannot substitute."),
    )
    return [{"code": code, "message": message, "required_action": action,
             "evidence_references": ["current package: no completed Q2 acquisition release"]}
            for code, message, action in rows]


def _preparation_identity(root, protected, historical):
    return {
        "schema_version": PREPARATION_SCHEMA, "use_profile": Q2_PROFILE,
        "current_package": CURRENT_PACKAGE.as_posix(), "protected_inputs": protected,
        "historical_protected_inputs": historical,
        "implementation_hashes": _implementation_hashes(root),
    }


def _preparation_markdown(report):
    blockers = "\n".join(
        f"- `{row['code']}` — {row['message']} Required action: {row['required_action']}"
        for row in report["blockers"]
    )
    legacy_codes = ", ".join(f"`{row['code']}`" for row in report["legacy_v1_readiness"]["blockers"])
    return f"""# ERBB2 Q2 software preparation — blocked real-data qualification

**Status: `{report['status']}`. Real Q2 qualification remains blocked.**

The versioned Q2 measurement contract, numerical checks and deterministic offline
workflow are prepared. No new acquisition, primary observation, biological
repeatability, fitting permission, cell-rate evidence, patient genotype, or
clinical release is claimed. Synthetic numerical fixtures are software tests only.

## Current package

- Legacy v1 readiness: `{report['legacy_v1_readiness']['status']}`; this historical outcome is preserved.
- Scientific qualification: `{report['scientific_qualification']}`.
- Protected input files rehashed unchanged: {report['protected_input_file_count']}.
- Observation or populated measurement-summary files created for this package: **0**.
- Q2 started: **false**; eligible for activity fit: **false**; eligible for cell-rate fit: **false**.
- Patient genotype verified: **false**; I-SPY1 transfer: **prohibited**; clinical release: **false**.

## Q2 v2 molecular-acquisition blockers

{blockers}

## Preserved legacy v1 outcome

The historical v1 report retains these six codes: {legacy_codes}. Its combined
longitudinal-linkage and derivative-training requirements are not reinterpreted
as universal Q2 v2 requirements, and its blocked outcome is unchanged.

## Required acquisition

Supply an immutable release with completed provenance, operation-specific rights,
declared target/control material and context, independent cultures with nested
technical observations, native images and reproducible densitometry settings,
explicit same-lysate/aliquot pY1248/total-HER2 pairing, matched controls, actual
molecular harvest time, calibration/linearity/saturation/LOQ evidence, and frozen
normalization/repeatability rules. Unknown training permission does not prevent
permitted measurement processing, but it keeps fitting eligibility false.

No author contact, wet-lab work, restricted access, figure digitization, fitting,
training, folding, GPU job, deployment, M1 promotion, or clinical release occurred.
"""


def prepare_current_package(*, root=ROOT, output_dir=None):
    """Write only a truthful blocked-preparation report; preserve every input."""
    root = Path(root).resolve()
    package = root / CURRENT_PACKAGE
    before = _protected_inputs(package)
    historical_before = _historical_inputs(root)
    legacy_blockers = _legacy_blockers(root, package)
    blockers = _current_v2_blockers()
    after = _protected_inputs(package)
    historical_after = _historical_inputs(root)
    if before != after or historical_before != historical_after:
        raise ContractError("protected_input_changed_during_preparation")
    identity = _preparation_identity(root, before, historical_before)
    config_hash = sha256_json(identity)
    output_dir = Path(output_dir) if output_dir else root / OUTPUT_PACKAGE / config_hash[:24]
    legacy_path = package / "q2-readiness.json"
    legacy = _json(legacy_path)
    report = {
        "schema_version": PREPARATION_SCHEMA, "created_at": FIXTURE_TIME,
        "status": "software_prepared", "use_profile": Q2_PROFILE,
        "configuration_hash": config_hash, "configuration_identity": identity,
        "real_data_readiness": {"status": "blocked", "ready_for_q2": False},
        "scientific_qualification": "unqualified", "blockers": blockers,
        "blocker_count": len(blockers),
        "legacy_v1_readiness": {
            "status": legacy["status"], "ready_for_q2": legacy["ready_for_q2"],
            "blocker_count": legacy["blocker_count"], "blockers": legacy_blockers,
            "sha256": sha256_file(legacy_path), "semantics_preserved": True,
            "combined_longitudinal_and_training_requirements_retained": True,
        },
        "protected_input_file_count": len(before),
        "protected_input_bytes": sum(row["bytes"] for row in before.values()),
        "protected_inputs": before, "protected_inputs_unchanged": True,
        "historical_protected_input_file_count": len(historical_before),
        "historical_protected_inputs": historical_before,
        "historical_protected_inputs_unchanged": True,
        "observation_contents_parsed": False, "observation_files_created": [],
        "populated_measurement_summaries_created": [],
        "q2_started": False, "q3_started": False,
        "eligible_for_activity_fit": False, "eligible_for_cell_rate_fit": False,
        "assay_calibrated_component": False, "qualified_activity_and_cell_rate_component": False,
        "m1_integration_or_promotion": "not_performed", "patient_genotype_verified": False,
        "ISPY1_transfer": "prohibited", "clinical_release": False,
        "source_files_modified": False, "synthetic_fixture_used_for_real_readiness": False,
        "resource_use": {"paid_api_calls": 0, "remote_gpu_jobs": 0, "training_jobs": 0, "folding_jobs": 0},
        "remaining_acquisition_requirements": [row["required_action"] for row in blockers],
    }
    markdown = _preparation_markdown(report).encode("utf-8")
    report["human_report"] = {"path": "q2-preparation-report.md", "sha256": hashlib.sha256(markdown).hexdigest()}
    writes = {"q2-preparation-report.md": _atomic_write_once(output_dir / "q2-preparation-report.md", markdown)}
    exported = export_artifact(output_dir / "q2-preparation-report.json", report)
    writes["q2-preparation-report.json"] = exported["status"]
    verification = verify_preparation(output_dir, root=root)
    return {
        "status": "software_prepared", "real_data_qualification": "blocked",
        "configuration_hash": config_hash, "output_dir": str(output_dir.resolve()),
        "blocker_count": len(blockers), "writes": writes, "verification": verification,
        "observation_files_created": [], "eligible_for_activity_fit": False,
        "eligible_for_cell_rate_fit": False, "clinical_release": False,
    }


def verify_preparation(output_dir, *, root=ROOT):
    root, output_dir = Path(root).resolve(), Path(output_dir)
    report = reimport_artifact(output_dir / "q2-preparation-report.json")
    if report.get("schema_version") != PREPARATION_SCHEMA or report.get("status") != "software_prepared":
        raise ContractError("invalid_preparation_report")
    current = _protected_inputs(root / CURRENT_PACKAGE)
    historical = _historical_inputs(root)
    if current != report["protected_inputs"] or historical != report["historical_protected_inputs"]:
        raise ContractError("stale_or_modified_protected_input")
    identity = _preparation_identity(root, current, historical)
    if sha256_json(identity) != report["configuration_hash"] or identity != report["configuration_identity"]:
        raise ContractError("stale_preparation_configuration")
    markdown = output_dir / report["human_report"]["path"]
    if hashlib.sha256(markdown.read_bytes()).hexdigest() != report["human_report"]["sha256"]:
        raise ContractError("preparation_markdown_hash_mismatch")
    forbidden = ("phosphorylation-observations.csv", "measurement-pairs.csv", "measurement-uncertainty.json")
    if any((output_dir / name).exists() for name in forbidden):
        raise ContractError("fabricated_current_package_observation_artifact")
    return {
        "status": "verified_software_prepared_real_data_blocked",
        "protected_input_file_count": len(current), "protected_inputs_unchanged": True,
        "configuration_current": True, "real_data_qualification": "blocked",
        "observation_files_created": [], "clinical_release": False,
    }


def _csv_payload(rows):
    rows = list(rows)
    if not rows:
        raise ContractError("cannot_write_empty_observation_artifact")
    fields = sorted({key for row in rows for key in row})
    import io
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in sorted(rows, key=lambda value: canonical_json(value)):
        writer.writerow({key: canonical_json(value) if isinstance(value, (dict, list)) else value for key, value in row.items()})
    return buffer.getvalue().encode("utf-8")


def _measurement_markdown(result):
    receipt = result["activity_assay_receipt"]
    qc = result["measurement_qc"]
    fixture = receipt["synthetic_fixture"]
    return f"""# ERBB2 phosphorylation Q2 measurement report

**State: `{result['status']}`.**

- Endpoint: `{ENDPOINT}`; profile: `{receipt['use_profile']}`.
- Release: `{receipt['release_id']}`; synthetic software fixture: **{str(fixture).lower()}**.
- Scientific qualification: `{receipt['scientific_qualification']}`.
- Observation pairs: {qc['pair_count']}; quantifiable pairs: {qc['quantifiable_pair_count']}.
- Independent target batches/cultures: {qc['target_biological_batch_count']}/{qc['target_biological_culture_count']}.
- Technical views are not biological replicates. Effects need not be positive or significant for measurement QC.
- The ratio is assay-relative, not absolute Y1248 occupancy or mutant-specific phosphorylation.
- Exact full-sequence attribution: **{str(receipt['identity_attribution']['exact_full_sequence_attribution']).lower()}**.
- Eligible for activity fit: **false**; eligible for cell-rate fit: **false**.
- Patient genotype verified: **false**; I-SPY1 transfer: **prohibited**; clinical release: **false**.

## Issues and limitations

{chr(10).join(f'- `{issue}`' for issue in qc['global_issues']) or '- No global QC issue was emitted.'}
{chr(10).join(f'- {issue}' for issue in qc['reagent_specific_qc_limitations'])}

Q2 does not establish Q3 cell linkage, Q4 held-out prediction, a calibrated
activity/cell-rate component, tissue transfer, or clinical validity. Any fitting
requires separate rights and evaluation gates. Synthetic fixtures never promote
real-data readiness.
"""


def _parse_failure(error, release):
    return {
        "status": "measurement_parse_rejected",
        "pairs": {}, "biological_units": {}, "contrasts": [],
        "measurement_qc": {
            "schema_version": MEASUREMENT_SCHEMA, "status": "measurement_parse_rejected",
            "errors": [{"reason": error.reason, "detail": str(error)}],
            "pair_count": 0, "quantifiable_pair_count": 0,
            "target_biological_batch_count": 0, "target_biological_culture_count": 0,
            "global_issues": [error.reason], "reagent_specific_qc_limitations": [],
            "observation_files_written": False, "synthetic_fixture": release.get("execution_purpose") == "software_fixture",
            "clinical_release": False,
        },
        "measurement_uncertainty": {
            "schema_version": MEASUREMENT_SCHEMA, "status": "unavailable_parse_rejected",
            "technical_intervals": [], "biological_intervals": [], "clinical_release": False,
        },
        "normalization_receipt": {
            **release.get("normalization", {}), "schema_version": MEASUREMENT_SCHEMA,
            "status": "not_executed_parse_rejected", "clinical_release": False,
        },
        "activity_assay_receipt": {
            "schema_version": MEASUREMENT_SCHEMA, "status": "measurement_parse_rejected",
            "release_id": release.get("release_id"), "use_profile": release.get("use_profile"),
            "endpoint": ENDPOINT, "measurement_qualified": False, "scientific_qualification": "unqualified",
            "synthetic_fixture": release.get("execution_purpose") == "software_fixture",
            "identity_attribution": {"exact_full_sequence_attribution": False, "structure_reuse_authorized": False},
            "eligible_for_activity_fit": False, "eligible_for_cell_rate_fit": False,
            "assay_calibrated_component": False, "qualified_activity_and_cell_rate_component": False,
            "held_out_evaluation": "not_run", "sequence_context_exact": False,
            "q4_partition_status": "not_created", "patient_genotype_verified": False,
            "ISPY1_transfer": "prohibited", "clinical_release": False,
        },
        "eligible_for_activity_fit": False, "eligible_for_cell_rate_fit": False, "clinical_release": False,
    }


def run_qualification(release_path, observation_path, *, root=ROOT, output_dir=None, fixture_mode=False):
    """Qualify supplied observations only; never substitutes a fixture for real data."""
    root = Path(root).resolve()
    release_path, observation_path = Path(release_path).resolve(), Path(observation_path).resolve()
    release = _json(release_path)
    observations_bytes_hash = sha256_file(observation_path)
    identity = dependency_identity(release, observations_bytes_hash, _implementation_hashes(root))
    config_hash = sha256_json(identity)
    output_dir = Path(output_dir) if output_dir else root / OUTPUT_PACKAGE / config_hash[:24]
    before = _protected_inputs(release_path.parent)
    try:
        rows = read_observation_document(observation_path)
        parsed = parse_observations(rows, release, release_root=release_path.parent, fixture_mode=fixture_mode)
        result = evaluate_measurements(parsed)
    except ContractError as error:
        # Metadata/source validation is repeated for the manifest if possible; a
        # rejected release still cannot produce observation/scientific artifacts.
        if release.get("schema_version") != RELEASE_SCHEMA:
            raise
        result = _parse_failure(error, release)
        parsed = None
    after = _protected_inputs(release_path.parent)
    if before != after:
        raise ContractError("source_input_changed_during_measurement")
    payloads = {}
    writes = {}

    def add_bytes(name, payload):
        payloads[name] = payload
        writes[name] = _atomic_write_once(output_dir / name, payload)

    def add_json(name, value):
        exported = export_artifact(output_dir / name, value)
        # export_artifact uses text mode and Windows may persist CRLF; seal the
        # exact bytes on disk rather than hashing a different in-memory newline form.
        payloads[name] = (output_dir / name).read_bytes()
        writes[name] = exported["status"]
        return exported["artifact"]

    if parsed is not None:
        add_bytes("phosphorylation-observations.csv", _csv_payload(list(parsed["observations"].values())))
        add_bytes("measurement-pairs.csv", _csv_payload(list(result["pairs"].values())))
    add_json("measurement-qc.json", result["measurement_qc"])
    add_json("normalization-receipt.json", result["normalization_receipt"])
    add_json("measurement-uncertainty.json", result["measurement_uncertainty"])
    add_json("activity-assay-receipt.json", result["activity_assay_receipt"])
    add_bytes("q2-qualification-report.md", _measurement_markdown(result).encode("utf-8"))
    dependencies = dependency_receipt({
        "release": sha256_file(release_path), "observations": observations_bytes_hash,
        **{f"code_{index}": digest for index, digest in enumerate(identity["implementation_hashes"].values())},
    })
    manifest = {
        "schema_version": MEASUREMENT_SCHEMA, "created_at": FIXTURE_TIME,
        "status": result["status"], "configuration_hash": config_hash,
        "configuration_identity": identity, **dependencies,
        "release_path": str(release_path), "observation_path": str(observation_path),
        "release_sha256": sha256_file(release_path), "observations_sha256": observations_bytes_hash,
        "release_root": str(release_path.parent), "implementation_hashes": identity["implementation_hashes"],
        "source_inputs_unchanged": before == after, "source_input_files": before,
        "scientific_qualification": result["activity_assay_receipt"]["scientific_qualification"],
        "synthetic_fixture": result["activity_assay_receipt"]["synthetic_fixture"],
        "eligible_for_activity_fit": False, "eligible_for_cell_rate_fit": False,
        "patient_genotype_verified": False, "ISPY1_transfer": "prohibited", "clinical_release": False,
        "artifacts": {name: {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}
                      for name, payload in payloads.items()},
    }
    exported = export_artifact(output_dir / "input-manifest.json", manifest)
    writes["input-manifest.json"] = exported["status"]
    verification = verify_measurement_export(output_dir, root=root)
    return {
        "status": result["status"], "configuration_hash": config_hash,
        "output_dir": str(output_dir.resolve()), "writes": writes,
        "scientific_qualification": manifest["scientific_qualification"],
        "synthetic_fixture": manifest["synthetic_fixture"], "verification": verification,
        "eligible_for_activity_fit": False, "eligible_for_cell_rate_fit": False,
        "clinical_release": False,
    }


def verify_measurement_export(output_dir, *, root=ROOT):
    """Reimport artifacts and invalidate changed source, pairing, rights or code."""
    root, output_dir = Path(root).resolve(), Path(output_dir)
    manifest = reimport_artifact(output_dir / "input-manifest.json")
    if manifest.get("schema_version") != MEASUREMENT_SCHEMA or manifest.get("clinical_release") is not False:
        raise ContractError("invalid_measurement_manifest")
    for name, declared in manifest["artifacts"].items():
        path = output_dir / name
        if not path.is_file() or sha256_file(path) != declared["sha256"]:
            raise ContractError("artifact_hash_mismatch", name)
    release_path, observation_path = Path(manifest["release_path"]), Path(manifest["observation_path"])
    if sha256_file(release_path) != manifest["release_sha256"] or sha256_file(observation_path) != manifest["observations_sha256"]:
        raise ContractError("stale_source_or_observation_dependency")
    release = _json(release_path)
    identity = dependency_identity(release, manifest["observations_sha256"], _implementation_hashes(root))
    if sha256_json(identity) != manifest["configuration_hash"] or identity != manifest["configuration_identity"]:
        raise ContractError("stale_profile_pairing_normalization_permission_or_code")
    validate_release(release, release_root=release_path.parent,
                     fixture_mode=release.get("execution_purpose") == "software_fixture")
    if _protected_inputs(release_path.parent) != manifest["source_input_files"]:
        raise ContractError("stale_or_modified_source_input")
    receipt = reimport_artifact(output_dir / "activity-assay-receipt.json")
    if receipt.get("measurement_qualified") and receipt.get("synthetic_fixture"):
        raise ContractError("synthetic_fixture_promoted_real_qualification")
    forbidden_true = ("eligible_for_activity_fit", "eligible_for_cell_rate_fit", "assay_calibrated_component",
                      "qualified_activity_and_cell_rate_component", "patient_genotype_verified", "clinical_release")
    if any(receipt.get(field) is not False for field in forbidden_true):
        raise ContractError("q2_promotion_boundary_violation")
    return {
        "status": "verified", "artifact_hashes_verified": True, "source_hashes_verified": True,
        "dependency_context_current": True, "measurement_status": receipt["status"],
        "synthetic_fixture": receipt["synthetic_fixture"], "clinical_release": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--release", type=Path, help="Immutable release JSON; omit for current blocked package")
    parser.add_argument("--observations", type=Path, help="UTF-8 CSV or JSON observation import")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fixture-mode", action="store_true", help="Explicitly run synthetic numerical fixtures only")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args(argv)
    if args.verify:
        if args.output is None:
            parser.error("--verify requires --output")
        if (args.output / "q2-preparation-report.json").is_file():
            result = verify_preparation(args.output, root=args.workspace)
        else:
            result = verify_measurement_export(args.output, root=args.workspace)
    elif args.release is None and args.observations is None:
        if args.fixture_mode:
            parser.error("--fixture-mode requires an explicit synthetic release")
        result = prepare_current_package(root=args.workspace, output_dir=args.output)
    elif args.release is None or args.observations is None:
        parser.error("--release and --observations must be supplied together")
    else:
        result = run_qualification(args.release, args.observations, root=args.workspace,
                                   output_dir=args.output, fixture_mode=args.fixture_mode)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
