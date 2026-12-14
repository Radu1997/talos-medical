"""Q2/Q3 measurement profiles and explicit phosphorylation observation joins.

This module validates immutable evidence references and supplied densitometry; it
is not an image-analysis program. A software fixture can exercise arithmetic but
can never establish real-data readiness, fitting eligibility, or clinical use.
The legacy combined acquisition/v1 preflight is intentionally not reimplemented
or weakened here.
"""
from __future__ import annotations

import copy
import csv
import io
import json
import math
import re
from pathlib import Path

from onkorag.data.spatial_mri.contract import ContractError, sha256_json
from onkorag.workflows.spatial_mri import sha256_file

RELEASE_SCHEMA = "talos.erbb2-phosphorylation.release.v2"
OBSERVATION_SCHEMA = "talos.erbb2-phosphorylation.observation.v2"
MEASUREMENT_SCHEMA = "talos.erbb2-phosphorylation.measurement.v2"
Q2_PROFILE = "q2_molecular_measurement_v2"
Q3_PROFILE = "q3_molecular_cellular_linkage_v2"
ENDPOINT = "relative_pHER2_Y1248_over_total_HER2"
ANALYTES = {"pHER2_Y1248", "total_HER2"}
PRIMARY_ORIGINS = {"measured"}
FIXTURE_ORIGINS = {"synthetic"}
BACKGROUND_FORMULAS = {"per_pixel", "integrated"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

PROFILES = {
    Q2_PROFILE: {
        "profile": Q2_PROFILE,
        "required_gates": (
            "provenance_integrity", "measurement_processing_rights",
            "declared_biological_identity", "culture_context_match",
            "molecular_pairing", "molecular_evidence",
        ),
        "requires_longitudinal_viable_counts": False,
        "requires_count_well_sister_groups": False,
        "requires_apoptosis_trajectories": False,
        "requires_wt_structure": False,
        "fixed_endpoint_requires_four_timepoints": False,
        "minimum_biological_batches_universal": False,
        "fit_training_rights_required_for_measurement_processing": False,
    },
    Q3_PROFILE: {
        "profile": Q3_PROFILE,
        "required_gates": (
            "provenance_integrity", "measurement_processing_rights",
            "declared_biological_identity", "culture_context_match",
            "molecular_pairing", "molecular_evidence",
            "longitudinal_molecular_count_linkage", "qualified_count_process",
        ),
        "requires_longitudinal_viable_counts": True,
        "requires_count_well_sister_groups": True,
        "requires_apoptosis_trajectories": "only_for_separate_proliferation_death_claims",
        "requires_wt_structure": False,
        "fixed_endpoint_requires_four_timepoints": False,
        "minimum_biological_batches_universal": False,
        "fit_training_rights_required_for_measurement_processing": False,
    },
}

REQUIRED_OBSERVATION_FIELDS = (
    "schema_version", "observation_id", "source_file_id", "source_sha256", "source_row_id",
    "release_id", "rights_receipt_id", "use_profile",
    "cell_context_id", "clone_id", "clone_role", "identity_evidence_ids",
    "biological_batch_id", "independent_culture_id", "biological_replicate_id",
    "technical_replicate_id", "lysate_id", "aliquot_id", "plate_id", "well_id",
    "time_hours", "time_zero_definition", "egf_value", "egf_unit", "treatment_status",
    "image_id", "blot_id", "membrane_id", "lane_id", "exposure_id", "roi_id",
    "analyte", "antibody_id", "catalog", "lot_status", "lot_value", "phosphosite",
    "raw_integrated_signal", "background_value", "background_formula", "roi_area",
    "corrected_signal", "intensity_units", "detector_calibration_id",
    "linearity_status", "saturation_status", "lod/loq_evidence_id",
    "paired_lysate_analyte_ids", "loading_control_id", "normalization_group_id",
    "control_observation_ids", "inclusion_status", "exclusion_reason", "reviewer_receipt",
    "origin", "processed_from", "clinical_release",
)
IDENTITY_FIELDS = (
    "observation_id", "source_file_id", "source_row_id", "release_id", "use_profile",
    "cell_context_id", "clone_id", "biological_batch_id", "independent_culture_id",
    "biological_replicate_id", "technical_replicate_id", "lysate_id", "aliquot_id",
    "image_id", "blot_id", "membrane_id", "lane_id", "exposure_id", "roi_id", "analyte",
)
CONTEXT_FIELDS = (
    "cell_context_id", "clone_id", "clone_role", "identity_status", "identity_evidence_ids",
    "parental_line", "expression_context", "PIK3CA_allele_state", "zygosity",
    "culture_dimension", "treatment_status", "egf_value", "egf_unit",
    "full_sequence_status", "structure_context_status",
)
SOURCE_FIELDS = (
    "source_file_id", "relative_path", "sha256", "origin", "kind", "processed_from",
)


def profile_definition(profile):
    """Return a copy so callers cannot mutate the registered profile."""
    if profile not in PROFILES:
        raise ContractError("unknown_measurement_profile", str(profile))
    return copy.deepcopy(PROFILES[profile])


def _text(row, field, *, allow_unknown=False):
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ContractError("missing_observation_field" if field in REQUIRED_OBSERVATION_FIELDS else "missing_field", field)
    value = value.strip()
    if not allow_unknown and value.casefold() in {"unknown", "not_evaluated"}:
        raise ContractError("unresolved_required_field", field)
    return value


def _list(value, field, *, allow_empty=False):
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            value = []
        elif stripped.startswith("["):
            value = json.loads(stripped)
        else:
            value = [item.strip() for item in stripped.split(";") if item.strip()]
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ContractError("invalid_identifier_list", field)
    result = [item.strip() for item in value]
    if len(set(result)) != len(result):
        raise ContractError("duplicate_identifier_in_list", field)
    if not result and not allow_empty:
        raise ContractError("missing_identifier_list", field)
    return result


def _number(row, field, *, nonnegative=False, positive=False):
    value = row.get(field)
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError as error:
            raise ContractError("invalid_numeric_field", field) from error
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ContractError("invalid_numeric_field", field)
    if nonnegative and value < 0 or positive and value <= 0:
        raise ContractError("invalid_numeric_field", field)
    return float(value)


def _boolean(row, field):
    value = row.get(field)
    if isinstance(value, str):
        if value.strip().casefold() == "false":
            return False
        if value.strip().casefold() == "true":
            return True
    if not isinstance(value, bool):
        raise ContractError("invalid_boolean_field", field)
    return value


def _digest(value, field="source_sha256"):
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value.casefold()):
        raise ContractError("invalid_source_hash", field)
    return value.casefold()


def _safe_relative(value):
    if not isinstance(value, str) or not value.strip():
        raise ContractError("unsafe_source_path", str(value))
    path = Path(value)
    if path.is_absolute() or path.drive or ".." in path.parts:
        raise ContractError("unsafe_source_path", value)
    return path


def _pik3ca_double_ki(value):
    text = str(value).casefold()
    if "e545k" not in text:
        return False
    return not any(phrase in text for phrase in ("no e545k", "no engineered", "not engineered", "wild-type", "wild type"))


def source_registry(release):
    sources = release.get("source_files")
    if not isinstance(sources, list) or not sources:
        raise ContractError("source_files_required")
    result = {}
    for source in sources:
        if not isinstance(source, dict):
            raise ContractError("invalid_source_record")
        for field in SOURCE_FIELDS:
            if field not in source:
                raise ContractError("missing_source_field", field)
        source_id = _text(source, "source_file_id")
        if source_id in result:
            raise ContractError("duplicate_source_file_id", source_id)
        _safe_relative(source["relative_path"])
        _digest(source["sha256"])
        _list(source["processed_from"], "processed_from", allow_empty=True)
        if source["kind"] not in {"native_image", "raw_densitometry", "densitometry_settings", "linearity_qc", "identity_record"}:
            raise ContractError("unsupported_source_kind", str(source["kind"]))
        if source["kind"] == "densitometry_settings":
            _text(source, "reviewer_receipt")
            if not isinstance(source.get("settings"), dict) or not source["settings"]:
                raise ContractError("reproducible_densitometry_settings_missing", source_id)
        result[source_id] = source
    for source in sources:
        for parent in _list(source["processed_from"], "processed_from", allow_empty=True):
            if parent not in result:
                raise ContractError("orphan_processed_from", parent)
    return result


def rights_registry(release):
    records = release.get("rights_receipts")
    if not isinstance(records, list) or not records:
        raise ContractError("rights_receipts_required")
    result = {}
    for record in records:
        if not isinstance(record, dict):
            raise ContractError("invalid_rights_receipt")
        receipt_id = _text(record, "rights_receipt_id")
        if receipt_id in result:
            raise ContractError("duplicate_rights_receipt", receipt_id)
        sources = _list(record.get("source_file_ids"), "source_file_ids")
        for operation in ("storage", "processing", "derivative_model_training"):
            if record.get(operation) not in {"permitted", "restricted", "unknown"}:
                raise ContractError("invalid_operation_permission", operation)
        _text(record, "permission_evidence")
        if record.get("publication_readability_implies_permission") is True:
            raise ContractError("publication_readability_is_not_permission")
        result[receipt_id] = {**record, "source_file_ids": sources}
    return result


def operation_rights(release, source_ids=None):
    """Evaluate each operation independently; readability grants no permission."""
    sources = source_registry(release)
    rights = rights_registry(release)
    selected = set(sources if source_ids is None else source_ids)
    if not selected or not selected.issubset(sources):
        raise ContractError("rights_source_scope_mismatch")
    covered = {operation: set() for operation in ("storage", "processing", "derivative_model_training")}
    for record in rights.values():
        for source_id in set(record["source_file_ids"]) & selected:
            for operation in covered:
                if record[operation] == "permitted":
                    covered[operation].add(source_id)
    states = {
        operation: "permitted" if selected <= covered[operation] else "unknown_or_restricted"
        for operation in covered
    }
    return {
        **states,
        "measurement_processing_permitted": states["storage"] == "permitted" and states["processing"] == "permitted",
        "eligible_for_activity_fit": False,
        "uncovered_source_file_ids": {
            operation: sorted(selected - covered[operation]) for operation in covered
        },
        "publication_readability_used_as_permission": False,
        "clinical_release": False,
    }


def _contexts(release):
    records = release.get("contexts")
    if not isinstance(records, list) or not records:
        raise ContractError("biological_contexts_required")
    result = {}
    for context in records:
        if not isinstance(context, dict):
            raise ContractError("invalid_biological_context")
        for field in CONTEXT_FIELDS:
            if field not in context:
                raise ContractError("missing_context_field", field)
        context_id = _text(context, "cell_context_id")
        if context_id in result:
            raise ContractError("duplicate_cell_context", context_id)
        if context["clone_role"] not in {"v777l_target", "targeted_wt_control", "parental_control"}:
            raise ContractError("unsupported_clone_role", str(context["clone_role"]))
        if context["identity_status"] not in {"exact", "declared", "incomplete", "unknown", "contradictory"}:
            raise ContractError("invalid_identity_status", str(context["identity_status"]))
        _list(context["identity_evidence_ids"], "identity_evidence_ids")
        if str(context["parental_line"]).casefold().replace("_", "-") != "mcf-10a":
            raise ContractError("culture_context_mismatch", "parental_line")
        if context["expression_context"] != "endogenous_not_cdna_overexpression":
            raise ContractError("culture_context_mismatch", "expression_context")
        if _pik3ca_double_ki(context["PIK3CA_allele_state"]):
            raise ContractError("double_knockin_context_rejected", context_id)
        if context["culture_dimension"] != "2D":
            raise ContractError("culture_context_mismatch", "culture_dimension")
        if context["clone_role"] == "v777l_target" and "heterozyg" not in str(context["zygosity"]).casefold():
            raise ContractError("target_zygosity_mismatch", context_id)
        _number(context, "egf_value", nonnegative=True)
        if context["egf_unit"] != "ng/mL":
            raise ContractError("incompatible_egf_unit", str(context["egf_unit"]))
        result[context_id] = context
    roles = {context["clone_role"] for context in records}
    if "v777l_target" not in roles or not roles & {"targeted_wt_control", "parental_control"}:
        raise ContractError("target_or_control_context_missing")
    return result


def _calibrations(release):
    records = release.get("detector_calibrations", [])
    if not isinstance(records, list):
        raise ContractError("invalid_detector_calibrations")
    result = {}
    for record in records:
        if not isinstance(record, dict):
            raise ContractError("invalid_detector_calibration")
        calibration_id = _text(record, "calibration_id")
        if calibration_id in result:
            raise ContractError("duplicate_detector_calibration", calibration_id)
        if record.get("analyte") not in ANALYTES:
            raise ContractError("invalid_calibration_analyte")
        scale = _number(record, "scale_factor", positive=True)
        for field in ("input_units", "output_units", "response_group", "evidence_id"):
            _text(record, field)
        if record.get("valid_cross_exposure") is not True:
            raise ContractError("cross_exposure_calibration_not_validated", calibration_id)
        result[calibration_id] = {**record, "scale_factor": scale}
    return result


def _normalization(release):
    value = release.get("normalization")
    if not isinstance(value, dict):
        raise ContractError("normalization_receipt_required")
    if value.get("endpoint") != ENDPOINT or value.get("log_base") != "natural":
        raise ContractError("unsupported_measurement_endpoint")
    if value.get("ratio_interpretation") != "assay_relative_not_site_occupancy":
        raise ContractError("invalid_ratio_interpretation")
    if value.get("loading_control_application") not in {"retained_not_applied", "applied_once"}:
        raise ContractError("invalid_loading_normalization")
    if value.get("qc_frozen_before_target_effects") is not True:
        raise ContractError("qc_not_frozen_before_effects")
    if value.get("strategy") not in {"matched_control", "shared_geometric_mean"}:
        raise ContractError("unsupported_reference_strategy")
    groups = value.get("reference_groups")
    if not isinstance(groups, list) or not groups:
        raise ContractError("reference_groups_required")
    group_ids = set()
    for group in groups:
        if not isinstance(group, dict):
            raise ContractError("invalid_reference_group")
        group_id = _text(group, "reference_group_id")
        if group_id in group_ids:
            raise ContractError("duplicate_reference_group", group_id)
        group_ids.add(group_id)
        _text(group, "target_biological_replicate_id")
        controls = _list(group.get("control_biological_replicate_ids"), "control_biological_replicate_ids")
        if group["target_biological_replicate_id"] in controls:
            raise ContractError("self_reference_rejected", group_id)
        if value["strategy"] == "matched_control" and len(controls) != 1:
            raise ContractError("matched_reference_requires_one_control", group_id)
    return value


def _repeatability(release):
    value = release.get("repeatability")
    if not isinstance(value, dict):
        raise ContractError("repeatability_rule_required")
    for field in ("minimum_independent_batches", "minimum_independent_cultures", "minimum_technical_pairs_per_culture"):
        number = value.get(field)
        if isinstance(number, bool) or not isinstance(number, int) or number < 1:
            raise ContractError("invalid_repeatability_rule", field)
    _text(value, "rationale")
    return value


def validate_release(release, *, profile=None, release_root=None, fixture_mode=False):
    """Validate metadata and optional immutable bytes without parsing outcomes."""
    if not isinstance(release, dict):
        raise ContractError("invalid_release_document")
    if release.get("schema_version") != RELEASE_SCHEMA:
        raise ContractError("unknown_release_schema", str(release.get("schema_version")))
    selected = profile or release.get("use_profile")
    definition = profile_definition(selected)
    if release.get("use_profile") != selected:
        raise ContractError("contradictory_profile_declaration")
    _text(release, "release_id")
    if release.get("clinical_release") is not False:
        raise ContractError("clinical_release_forbidden")
    expected = release.get("expected_context")
    if not isinstance(expected, dict):
        raise ContractError("expected_context_required")
    if expected.get("egf_unit") != "ng/mL":
        raise ContractError("incompatible_egf_unit", str(expected.get("egf_unit")))
    _number(expected, "egf_value", nonnegative=True)
    _number(expected, "time_hours", positive=True)
    if expected.get("treatment_status") != "untreated":
        raise ContractError("treated_context_rejected")
    purpose = release.get("execution_purpose", "real_measurement_qualification")
    if purpose not in {"real_measurement_qualification", "software_fixture"}:
        raise ContractError("unknown_execution_purpose", str(purpose))
    if purpose == "software_fixture" and not fixture_mode:
        raise ContractError("synthetic_fixture_cannot_qualify_real_data")
    if purpose == "real_measurement_qualification" and fixture_mode:
        raise ContractError("fixture_mode_requires_synthetic_release")
    sources = source_registry(release)
    allowed_origins = FIXTURE_ORIGINS if purpose == "software_fixture" else PRIMARY_ORIGINS
    for source in sources.values():
        if source["origin"] not in allowed_origins:
            raise ContractError("primary_observation_origin_rejected", str(source["origin"]))
    rights = rights_registry(release)
    for record in rights.values():
        if not set(record["source_file_ids"]).issubset(sources):
            raise ContractError("rights_source_scope_mismatch")
    permissions = operation_rights(release)
    if not permissions["measurement_processing_permitted"]:
        raise ContractError("measurement_processing_not_permitted")
    contexts = _contexts(release)
    calibrations = _calibrations(release)
    normalization = _normalization(release)
    repeatability = _repeatability(release)
    verified_sources = {}
    if release_root is not None:
        root = Path(release_root).resolve()
        for source_id, source in sources.items():
            path = (root / _safe_relative(source["relative_path"])).resolve()
            try:
                path.relative_to(root)
            except ValueError as error:
                raise ContractError("unsafe_source_path", source_id) from error
            if not path.is_file() or sha256_file(path) != source["sha256"]:
                raise ContractError("source_hash_mismatch", source_id)
            verified_sources[source_id] = {"sha256": source["sha256"], "bytes": path.stat().st_size, "verified": True}
    return {
        "release": release,
        "profile": definition,
        "contexts": contexts,
        "sources": sources,
        "rights": rights,
        "permissions": permissions,
        "calibrations": calibrations,
        "normalization": normalization,
        "repeatability": repeatability,
        "verified_sources": verified_sources,
        "fixture_mode": purpose == "software_fixture",
        "scientific_qualification": "synthetic_software_fixture_only" if purpose == "software_fixture" else "unqualified",
    }


def _pairs_value(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as error:
            raise ContractError("invalid_analyte_pair_mapping") from error
    if not isinstance(value, dict) or set(value) != ANALYTES:
        raise ContractError("invalid_analyte_pair_mapping")
    if any(not isinstance(item, str) or not item.strip() for item in value.values()):
        raise ContractError("invalid_analyte_pair_mapping")
    return {key: item.strip() for key, item in value.items()}


def _csv_value(key, value):
    if key in {"identity_evidence_ids", "control_observation_ids", "processed_from"}:
        return _list(value, key, allow_empty=key != "identity_evidence_ids")
    if key == "paired_lysate_analyte_ids":
        return _pairs_value(value)
    if key == "clinical_release":
        return _boolean({key: value}, key)
    return value


def read_observation_document(source):
    """Read bounded UTF-8 CSV/JSON, rejecting duplicate JSON keys."""
    if isinstance(source, (str, Path)):
        raw = Path(source).read_bytes()
        if len(raw) > 50 * 1024 * 1024:
            raise ContractError("observation_document_too_large")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ContractError("observation_document_must_be_utf8") from error
        suffix = Path(source).suffix.casefold()
    else:
        raise ContractError("observation_path_required")
    if suffix == ".csv":
        reader = csv.DictReader(io.StringIO(text, newline=""))
        if reader.fieldnames is None or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ContractError("duplicate_observation_column")
        return [{key: _csv_value(key, value) for key, value in row.items()} for row in reader]
    if suffix != ".json":
        raise ContractError("unsupported_observation_format", suffix)

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ContractError("duplicate_json_key", key)
            result[key] = value
        return result

    value = json.loads(text, object_pairs_hook=unique, parse_constant=lambda item: (_ for _ in ()).throw(ValueError(item)))
    rows = value.get("observations") if isinstance(value, dict) else value
    if not isinstance(rows, list):
        raise ContractError("observation_array_required")
    return rows


def _source_lineage(sources, source_id):
    seen = set()
    pending = [source_id]
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        pending.extend(_list(sources[current]["processed_from"], "processed_from", allow_empty=True))
    return seen


def parse_observations(rows, release, *, release_root=None, fixture_mode=False):
    """Validate row contents and source relationships without positional pairing."""
    validated = validate_release(release, release_root=release_root, fixture_mode=fixture_mode)
    if not isinstance(rows, list) or not rows:
        raise ContractError("observations_required")
    if len(rows) > 200000:
        raise ContractError("too_many_observations")
    contexts, sources = validated["contexts"], validated["sources"]
    observations = {}
    raw_evidence = {}
    for index, original in enumerate(rows):
        if not isinstance(original, dict):
            raise ContractError("invalid_observation_row", str(index))
        row = dict(original)
        for field in REQUIRED_OBSERVATION_FIELDS:
            if field not in row:
                raise ContractError("missing_observation_field", field)
        if row["schema_version"] != OBSERVATION_SCHEMA:
            raise ContractError("unknown_observation_schema", str(row["schema_version"]))
        if row["use_profile"] != validated["profile"]["profile"]:
            raise ContractError("observation_profile_mismatch")
        if row["release_id"] != release["release_id"]:
            raise ContractError("observation_release_mismatch")
        if row["clinical_release"] is not False:
            raise ContractError("clinical_release_forbidden")
        observation_id = _text(row, "observation_id")
        if observation_id in observations:
            raise ContractError("duplicate_observation_id", observation_id)
        source_id = _text(row, "source_file_id")
        if source_id not in sources or sources[source_id]["kind"] != "raw_densitometry":
            raise ContractError("invalid_densitometry_source", source_id)
        if _digest(row["source_sha256"]) != sources[source_id]["sha256"]:
            raise ContractError("source_hash_mismatch", observation_id)
        source_row = _text(row, "source_row_id")
        evidence_key = (source_id, source_row)
        if evidence_key in raw_evidence:
            raise ContractError("raw_evidence_reused_under_new_id", observation_id)
        raw_evidence[evidence_key] = observation_id
        processed_from = _list(row["processed_from"], "processed_from")
        if source_id not in processed_from:
            raise ContractError("observation_lineage_mismatch", observation_id)
        lineage = _source_lineage(sources, source_id)
        if not any(sources[item]["kind"] == "native_image" for item in lineage):
            raise ContractError("native_image_evidence_missing", observation_id)
        if not any(sources[item]["kind"] == "densitometry_settings" for item in lineage):
            raise ContractError("reproducible_densitometry_settings_missing", observation_id)
        if row["rights_receipt_id"] not in validated["rights"] or source_id not in validated["rights"][row["rights_receipt_id"]]["source_file_ids"]:
            raise ContractError("observation_rights_mismatch", observation_id)
        if row["origin"] != sources[source_id]["origin"]:
            raise ContractError("observation_origin_mismatch", observation_id)
        context = contexts.get(row["cell_context_id"])
        if context is None or row["clone_id"] != context["clone_id"] or row["clone_role"] != context["clone_role"]:
            raise ContractError("observation_context_identity_mismatch", observation_id)
        declared_identity = set(_list(row["identity_evidence_ids"], "identity_evidence_ids"))
        if declared_identity != set(_list(context["identity_evidence_ids"], "identity_evidence_ids")):
            raise ContractError("identity_evidence_mismatch", observation_id)
        if row["analyte"] not in ANALYTES:
            raise ContractError("invalid_or_missing_analyte", observation_id)
        expected_site = "Y1248" if row["analyte"] == "pHER2_Y1248" else "not_applicable"
        if row["phosphosite"] != expected_site:
            raise ContractError("analyte_phosphosite_mismatch", observation_id)
        for field in ("antibody_id", "catalog", "image_id", "blot_id", "membrane_id", "lane_id", "exposure_id", "roi_id", "lod/loq_evidence_id", "reviewer_receipt"):
            _text(row, field)
        if row["lot_status"] not in {"reported", "unknown"}:
            raise ContractError("invalid_antibody_lot_status", observation_id)
        if row["lot_status"] == "reported":
            _text(row, "lot_value")
        elif str(row["lot_value"]).casefold() != "unknown":
            raise ContractError("unknown_lot_cannot_be_inferred", observation_id)
        expected = release["expected_context"]
        for field in ("time_hours", "egf_value"):
            row[field] = _number(row, field, positive=field == "time_hours", nonnegative=field == "egf_value")
            if row[field] != float(expected[field]):
                raise ContractError("culture_context_mismatch", f"{observation_id}:{field}")
        if row["egf_unit"] != "ng/mL":
            raise ContractError("incompatible_egf_unit", observation_id)
        if row["treatment_status"] != expected["treatment_status"] or context["treatment_status"] != expected["treatment_status"]:
            raise ContractError("treated_context_rejected", observation_id)
        if float(context["egf_value"]) != float(expected["egf_value"]):
            raise ContractError("culture_context_mismatch", observation_id)
        if context["egf_unit"] != "ng/mL":
            raise ContractError("incompatible_egf_unit", observation_id)
        if row["egf_value"] != float(context["egf_value"]) or row["treatment_status"] != context["treatment_status"]:
            raise ContractError("contradictory_row_context", observation_id)
        if row["background_formula"] not in BACKGROUND_FORMULAS:
            raise ContractError("unknown_background_formula", observation_id)
        for field in ("raw_integrated_signal", "background_value", "corrected_signal"):
            row[field] = _number(row, field)
        row["roi_area"] = _number(row, "roi_area", positive=True)
        for field in ("loading_control_value", "loading_normalized_signal", "loq_value"):
            if field in row and row[field] not in (None, ""):
                row[field] = _number(row, field)
        if row["linearity_status"] != "within_validated_linear_range":
            row["row_qc_failure"] = "outside_validated_linear_range"
        if row["saturation_status"] not in {"not_saturated", "saturated"}:
            raise ContractError("invalid_saturation_status", observation_id)
        if row.get("quantification_status", "quantifiable") not in {"quantifiable", "below_loq", "below_lod"}:
            raise ContractError("invalid_quantification_status", observation_id)
        if row["inclusion_status"] not in {"included", "excluded"}:
            raise ContractError("invalid_inclusion_status", observation_id)
        if row["inclusion_status"] == "excluded":
            _text(row, "exclusion_reason")
        pair_ids = _pairs_value(row["paired_lysate_analyte_ids"])
        if pair_ids[row["analyte"]] != observation_id:
            raise ContractError("self_pair_mapping_mismatch", observation_id)
        row["paired_lysate_analyte_ids"] = pair_ids
        row["identity_evidence_ids"] = sorted(declared_identity)
        row["control_observation_ids"] = _list(row["control_observation_ids"], "control_observation_ids", allow_empty=True)
        row["processed_from"] = processed_from
        observations[observation_id] = row
    for row in observations.values():
        other_id = row["paired_lysate_analyte_ids"]["total_HER2" if row["analyte"] == "pHER2_Y1248" else "pHER2_Y1248"]
        other = observations.get(other_id)
        if other is None:
            raise ContractError("orphan_analyte_pair", row["observation_id"])
        if other["paired_lysate_analyte_ids"] != row["paired_lysate_analyte_ids"]:
            raise ContractError("nonreciprocal_analyte_pair", row["observation_id"])
        for field in ("release_id", "use_profile", "cell_context_id", "clone_id", "clone_role", "biological_batch_id", "independent_culture_id", "biological_replicate_id", "technical_replicate_id", "lysate_id", "time_hours", "time_zero_definition", "egf_value", "egf_unit", "treatment_status", "normalization_group_id"):
            if row[field] != other[field]:
                raise ContractError("cross_lysate_or_context_pair_rejected", f"{row['observation_id']}:{field}")
        if row["aliquot_id"] != other["aliquot_id"] and not row.get("pairing_validation_id"):
            raise ContractError("unvalidated_aliquot_pair", row["observation_id"])
        if row["loading_control_id"] != other["loading_control_id"]:
            raise ContractError("loading_control_pair_mismatch", row["observation_id"])
    return {"observations": observations, **validated}


def q3_linkage_gate(release):
    """Q3 adds longitudinal count linkage; Q2 never calls this gate."""
    profile_definition(release.get("use_profile"))
    if release["use_profile"] != Q3_PROFILE:
        return {"status": "not_applicable", "eligible_for_cell_rate_fit": False}
    linkage = release.get("q3_linkage")
    if not isinstance(linkage, dict):
        return {"status": "blocked", "reasons": ["q3_linkage_missing"], "eligible_for_cell_rate_fit": False}
    reasons = []
    times = linkage.get("observed_timepoints_hours")
    if not isinstance(times, list) or len(set(times)) < 4 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in times):
        reasons.append("time_resolved_molecular_count_linkage_missing")
    count = linkage.get("qualified_count_process")
    if not isinstance(count, dict) or count.get("status") != "qualified" or count.get("count_units") != "viable_cells_per_well":
        reasons.append("qualified_count_process_missing")
    groups = linkage.get("sister_well_groups")
    if not isinstance(groups, list) or not groups:
        reasons.append("count_well_sister_groups_missing")
    else:
        for group in groups:
            if not isinstance(group, dict) or not group.get("molecular_lysate_id") or not group.get("count_well_ids"):
                reasons.append("incomplete_molecular_count_linkage")
                break
    separate = linkage.get("separate_rate_estimation_requested") is True
    if separate and (not isinstance(linkage.get("death_receipt"), dict) or linkage["death_receipt"].get("status") != "qualified"):
        reasons.append("separate_death_evidence_missing")
    return {
        "status": "passed" if not reasons else "blocked",
        "reasons": list(dict.fromkeys(reasons)),
        "rate_claim": "separate_proliferation_and_death" if separate else "net_growth_only",
        "eligible_for_cell_rate_fit": False,
        "clinical_release": False,
    }


def dependency_identity(release, observations_sha256, implementation_hashes):
    """Bind profile, rights, sources, pairing, normalization and code for replay."""
    if not isinstance(observations_sha256, str) or not SHA256_RE.fullmatch(observations_sha256):
        raise ContractError("invalid_observations_hash")
    return {
        "schema_version": MEASUREMENT_SCHEMA,
        "release": release,
        "observations_sha256": observations_sha256,
        "implementation_hashes": dict(sorted(implementation_hashes.items())),
    }


def configuration_hash(identity):
    return sha256_json(identity)
