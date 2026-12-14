#!/usr/bin/env python3
"""Read-only contract validation for completed acquisition receipts.

Observation files may be streamed for byte counts and SHA-256, but their contents
are never parsed. This validator does not authorize acquisition, Q2/Q3, fitting,
or training, and it never writes a validation receipt or modifies its inputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path, PureWindowsPath
from typing import Any, Iterable

MAX_RECEIPT_BYTES = 5 * 1024 * 1024
HASH_CHUNK_BYTES = 1024 * 1024
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")

GATE_IDS = (
    "provenance_integrity",
    "intended_use_rights",
    "exact_biological_identity",
    "culture_context_match",
    "replicate_linkage",
    "molecular_evidence",
    "longitudinal_viable_counts",
    "separate_rate_evidence",
)
MANDATORY_Q3_GATES = GATE_IDS[:-1]
EARLY_FAILURE_LABELS = {
    "provenance_integrity": "rejected_provenance",
    "intended_use_rights": "metadata_only_rights_unresolved",
    "exact_biological_identity": "rejected_context_identity",
    "culture_context_match": "rejected_context_mismatch",
    "replicate_linkage": "rejected_linkage",
}
FORBIDDEN_PAYLOAD_KEYS = {
    "observation_rows",
    "observations",
    "measurement_rows",
    "training_rows",
    "test_rows",
    "split_assignments",
    "posterior_samples",
    "fitted_parameters",
    "model_weights",
}
RIGHTS_LISTS = {
    "numeric_table_rights": "numeric_table",
    "blot_image_rights": "blot_image",
    "instrument_file_rights": "instrument_file",
    "sequence_and_clone_record_rights": "sequence_and_clone_record",
}
SOURCE_REFERENCE_KEYS = {
    "observation_table_source_id",
    "complete_assayed_sequence_source_id",
    "randomized_well_layout_source_id",
    "validation_evidence_source_id",
    "complete_exclusions_log_source_id",
}
SOURCE_LIST_REFERENCE_KEYS = {
    "processed_from_source_ids",
    "raw_uncropped_image_source_ids",
    "image_acquisition_metadata_source_ids",
    "complete_lane_map_source_ids",
    "raw_densitometry_output_source_ids",
    "raw_instrument_output_source_ids",
    "calibration_and_qc_source_ids",
    "raw_native_output_source_ids",
    "plate_layout_source_ids",
    "terms_document_source_ids",
    "input_source_ids",
    "output_source_ids",
    "source_ids",
    "terms_documents",
}


def _stream_sha256(path: Path) -> tuple[str, int]:
    """Stream bytes solely for integrity verification; never parse contents."""
    digest = hashlib.sha256()
    byte_count = 0
    with Path(path).open("rb") as handle:
        while True:
            chunk = handle.read(HASH_CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
            byte_count += len(chunk)
    return digest.hexdigest(), byte_count


def _no_duplicate_keys(pairs: Iterable[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> None:
    raise ValueError(f"non-finite JSON number: {value}")


def load_receipt(path: str | Path) -> dict[str, Any]:
    """Load only the receipt JSON, enforcing size and duplicate-key limits."""
    receipt_path = Path(path)
    size = receipt_path.stat().st_size
    if size > MAX_RECEIPT_BYTES:
        raise ValueError(f"receipt exceeds {MAX_RECEIPT_BYTES} bytes")
    raw = receipt_path.read_bytes()
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError(f"receipt exceeds {MAX_RECEIPT_BYTES} bytes")
    value = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_no_duplicate_keys,
        parse_constant=_reject_nonfinite,
    )
    if not isinstance(value, dict):
        raise ValueError("receipt root must be a JSON object")
    return value


def _present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() not in {"", "unknown", "not_evaluated"}
    if isinstance(value, (list, tuple, dict, set)):
        return bool(value)
    return True


def _all_present(section: dict[str, Any], fields: Iterable[str]) -> bool:
    return all(_present(section.get(field)) for field in fields)


def _all_true(section: dict[str, Any], fields: Iterable[str]) -> bool:
    return all(section.get(field) is True for field in fields)


def _string(value: Any) -> str:
    return value.strip().casefold() if isinstance(value, str) else ""


def _number_list(value: Any) -> list[float]:
    if not isinstance(value, list):
        return []
    result = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            return []
        if not math.isfinite(item):
            return []
        result.append(float(item))
    return result


def _path_has_escape(value: str) -> bool:
    normalized = value.replace("\\", "/")
    parts = normalized.split("/")
    windows = PureWindowsPath(value)
    return (
        not normalized
        or normalized.startswith("/")
        or windows.is_absolute()
        or bool(windows.drive)
        or any(part == ".." for part in parts)
    )


class ReceiptValidator:
    def __init__(
        self,
        receipt: dict[str, Any],
        receipt_path: str | Path | None = None,
        workspace_root: str | Path | None = None,
    ) -> None:
        self.receipt = receipt
        self.receipt_path_input = Path(receipt_path) if receipt_path else None
        self.workspace = Path(workspace_root or Path.cwd()).resolve()
        self.errors: list[dict[str, str]] = []
        self.checks_total = 0
        self.registry: dict[str, str] = {}
        self.snapshots: dict[Path, tuple[str, int]] = {}
        self.source_hashes: dict[str, str] = {}
        self.source_integrity_ok = True
        self.spec_binding_ok = False
        self.read_only_verified = False
        self.derived: dict[str, str] = {}
        self.allowed_labels: list[str] = []
        self.expected_rate_label = "not_evaluated"

    def check(self, condition: bool, code: str, message: str) -> bool:
        self.checks_total += 1
        if not condition:
            self.errors.append({"code": code, "message": message})
        return condition

    def section(self, key: str) -> dict[str, Any]:
        value = self.receipt.get(key)
        if isinstance(value, dict):
            return value
        self.check(False, "invalid_section", f"{key} must be an object")
        return {}

    def list_section(self, key: str) -> list[Any]:
        value = self.receipt.get(key)
        if isinstance(value, list):
            return value
        self.check(False, "invalid_section", f"{key} must be an array")
        return []

    def register(self, identifier: Any, kind: str, location: str) -> None:
        if not _present(identifier):
            self.check(False, "missing_evidence_id", f"{location} requires an identifier")
            return
        identifier = str(identifier)
        if identifier in self.registry:
            self.check(
                False,
                "duplicate_evidence_id",
                f"{identifier} is registered more than once ({location})",
            )
            return
        self.registry[identifier] = kind

    def safe_path(self, value: Any, base: Path, label: str) -> Path | None:
        if not isinstance(value, str) or _path_has_escape(value):
            self.check(
                False,
                "unsafe_relative_path",
                f"{label} must be a nonempty relative path without absolute roots or '..'",
            )
            return None
        candidate = (base / Path(*value.replace("\\", "/").split("/"))).resolve()
        try:
            candidate.relative_to(base.resolve())
        except ValueError:
            self.check(False, "path_escape", f"{label} resolves outside its permitted directory")
            return None
        return candidate

    def snapshot(self, path: Path, label: str) -> tuple[str, int] | None:
        if path in self.snapshots:
            return self.snapshots[path]
        try:
            digest, byte_count = _stream_sha256(path)
        except (OSError, ValueError) as exc:
            self.check(False, "file_read_failed", f"Cannot hash {label}: {exc}")
            return None
        self.snapshots[path] = (digest, byte_count)
        return digest, byte_count

    def scan_forbidden(self, value: Any, location: str = "$") -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key.casefold() in FORBIDDEN_PAYLOAD_KEYS:
                    self.check(
                        False,
                        "embedded_observation_or_model_payload",
                        f"Forbidden embedded payload at {location}.{key}",
                    )
                self.scan_forbidden(child, f"{location}.{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value):
                self.scan_forbidden(child, f"{location}[{index}]")

    def validate_scope_and_submission(self) -> None:
        self.check(self.receipt.get("template_only") is False, "template_not_completed", "template_only must be false")
        scope = self.section("template_scope")
        submission = self.section("submission")
        self.check(
            scope.get("actual_submission_included") is True,
            "actual_submission_required",
            "template_scope.actual_submission_included must be true",
        )
        self.check(
            scope.get("observation_data_included") is False,
            "embedded_observation_declaration",
            "template_scope.observation_data_included must remain false",
        )
        for field in (
            "q2_q3_started",
            "fitting_or_training_started",
            "source_data_modified",
            "m0_m1_modified",
            "git_commit_created",
        ):
            self.check(scope.get(field) is False, "scope_boundary_violation", f"template_scope.{field} must be false")
        self.check(
            submission.get("submission_status") in {"submitted", "evaluated"},
            "invalid_submission_status",
            "submission_status must be submitted or evaluated",
        )
        self.check(
            submission.get("submission_type") in {"archived_primary_evidence", "prospective_experimental_evidence", "mixed"},
            "invalid_submission_type",
            "submission_type is outside the controlled vocabulary",
        )
        for field in ("receipt_id", "release_id", "source_description", "custodian_or_laboratory", "transfer_provenance"):
            self.check(_present(submission.get(field)), "missing_submission_metadata", f"submission.{field} is required")
        self.check(submission.get("restricted_data_accessed") is False, "restricted_access_boundary", "restricted_data_accessed must be false")
        self.check(submission.get("patient_records_used") is False, "patient_data_boundary", "patient_records_used must be false")
        self.check(submission.get("donor_identifiers_collected") is False, "donor_identifier_boundary", "donor_identifiers_collected must be false")

        release = self.safe_path(submission.get("release_directory"), self.workspace, "submission.release_directory")
        receipt_path = None
        if self.receipt_path_input is not None:
            receipt_path = self.receipt_path_input.resolve()
        elif release is not None:
            receipt_path = (release / "acquisition-receipt.json").resolve()
        if release is not None and receipt_path is not None:
            try:
                receipt_path.relative_to(release)
                self.check(True, "receipt_location", "Receipt is inside the release")
            except ValueError:
                self.check(False, "receipt_outside_release", "The receipt must be located inside submission.release_directory")
            if receipt_path.exists() and receipt_path.stat().st_size > MAX_RECEIPT_BYTES:
                self.check(False, "receipt_too_large", "Receipt exceeds 5 MiB")
            else:
                self.snapshot(receipt_path, "receipt")

        specification = self.safe_path(scope.get("specification_path"), self.workspace, "template_scope.specification_path")
        declared_hash = scope.get("specification_sha256_to_bind_at_use")
        if not isinstance(declared_hash, str) or not SHA256_RE.fullmatch(declared_hash):
            self.check(False, "invalid_specification_hash", "A SHA-256 specification binding is required")
        if specification is not None:
            result = self.snapshot(specification, "acquisition specification")
            if result is not None:
                actual_hash = result[0]
                self.spec_binding_ok = isinstance(declared_hash, str) and actual_hash == declared_hash.lower()
                self.check(self.spec_binding_ok, "specification_hash_mismatch", "Specification binding does not match the actual file")

    def validate_sources(self) -> None:
        release_value = self.section("submission").get("release_directory")
        release = self.safe_path(release_value, self.workspace, "submission.release_directory")
        sources = self.list_section("source_files")
        for index, source in enumerate(sources):
            location = f"source_files[{index}]"
            if not isinstance(source, dict):
                self.check(False, "invalid_source_record", f"{location} must be an object")
                self.source_integrity_ok = False
                continue
            source_id = source.get("source_id")
            self.register(source_id, "source", location)
            for field in (
                "file_name",
                "relative_path",
                "retrieved_or_transferred_at",
                "retrieval_or_transfer_method",
                "custodian",
                "content_type",
                "evidence_class",
                "source_relationship",
                "raw_processed_digitized_simulated_or_curated",
            ):
                if not _present(source.get(field)):
                    self.source_integrity_ok = False
            self.check(source.get("human_data_scope") == "established_cell_lines_only", "human_data_scope", f"{location} must be limited to established cell lines")
            self.check(source.get("clinical_release") is False, "clinical_release_boundary", f"{location}.clinical_release must be false")
            declared_hash = source.get("sha256")
            declared_bytes = source.get("bytes")
            if not isinstance(declared_hash, str) or not SHA256_RE.fullmatch(declared_hash):
                self.check(False, "invalid_source_hash", f"{location}.sha256 must be SHA-256")
                self.source_integrity_ok = False
            if isinstance(declared_bytes, bool) or not isinstance(declared_bytes, int) or declared_bytes < 0:
                self.check(False, "invalid_source_byte_count", f"{location}.bytes must be a nonnegative integer")
                self.source_integrity_ok = False
            if release is None:
                self.source_integrity_ok = False
                continue
            path = self.safe_path(source.get("relative_path"), release, f"{location}.relative_path")
            if path is None:
                self.source_integrity_ok = False
                continue
            result = self.snapshot(path, f"source {source_id}")
            if result is None:
                self.source_integrity_ok = False
                continue
            actual_hash, actual_bytes = result
            if isinstance(source_id, str):
                self.source_hashes[source_id] = actual_hash
            hash_matches = isinstance(declared_hash, str) and actual_hash == declared_hash.lower()
            bytes_match = isinstance(declared_bytes, int) and not isinstance(declared_bytes, bool) and actual_bytes == declared_bytes
            self.check(hash_matches, "source_hash_mismatch", f"SHA-256 mismatch for source {source_id}")
            self.check(bytes_match, "source_byte_count_mismatch", f"Byte-count mismatch for source {source_id}")
            self.source_integrity_ok = self.source_integrity_ok and hash_matches and bytes_match

    def collect_registry(self) -> None:
        for index, context in enumerate(self.list_section("biological_contexts")):
            if isinstance(context, dict):
                self.register(context.get("cell_context_id"), "context", f"biological_contexts[{index}]")
                self.check(context.get("clinical_release") is False, "clinical_release_boundary", f"biological_contexts[{index}].clinical_release must be false")
            else:
                self.check(False, "invalid_context_record", f"biological_contexts[{index}] must be an object")
        linkage = self.section("replicate_linkage")
        groups = linkage.get("sister_well_groups", [])
        if not isinstance(groups, list):
            self.check(False, "invalid_sister_well_groups", "sister_well_groups must be an array")
            groups = []
        for index, group in enumerate(groups):
            if isinstance(group, dict):
                self.register(group.get("sister_well_group_id"), "sister_well", f"sister_well_groups[{index}]")
            else:
                self.check(False, "invalid_sister_well_record", f"sister_well_groups[{index}] must be an object")
        antibodies = self.section("molecular_package").get("antibodies", [])
        if not isinstance(antibodies, list):
            self.check(False, "invalid_antibodies", "antibodies must be an array")
            antibodies = []
        for index, antibody in enumerate(antibodies):
            if isinstance(antibody, dict):
                self.register(antibody.get("antibody_id"), "antibody", f"antibodies[{index}]")
            else:
                self.check(False, "invalid_antibody_record", f"antibodies[{index}] must be an object")
        rights = self.section("rights_assessment")
        for list_name in RIGHTS_LISTS:
            records = rights.get(list_name, [])
            if not isinstance(records, list):
                self.check(False, "invalid_rights_records", f"{list_name} must be an array")
                continue
            for index, record in enumerate(records):
                if isinstance(record, dict):
                    self.register(record.get("rights_receipt_id"), "rights", f"{list_name}[{index}]")
                else:
                    self.check(False, "invalid_rights_record", f"{list_name}[{index}] must be an object")
        transformations = self.section("provenance_integrity").get("transformation_records", [])
        if not isinstance(transformations, list):
            self.check(False, "invalid_transformations", "transformation_records must be an array")
            transformations = []
        release = self.safe_path(self.section("submission").get("release_directory"), self.workspace, "submission.release_directory")
        for index, record in enumerate(transformations):
            if not isinstance(record, dict):
                self.check(False, "invalid_transformation_record", f"transformation_records[{index}] must be an object")
                continue
            self.register(record.get("transformation_id"), "transformation", f"transformation_records[{index}]")
            code_path = record.get("code_path")
            if code_path is not None and release is not None:
                path = self.safe_path(code_path, release, f"transformation_records[{index}].code_path")
                if path is not None:
                    result = self.snapshot(path, f"transformation code {record.get('transformation_id')}")
                    declared = record.get("code_sha256")
                    if result is not None:
                        self.check(
                            isinstance(declared, str) and result[0] == declared.lower(),
                            "transformation_code_hash_mismatch",
                            f"Transformation code hash mismatch at index {index}",
                        )

    def validate_reference(self, value: Any, kind: str, location: str, required: bool = False) -> bool:
        if not _present(value):
            if required:
                self.check(False, "missing_evidence_reference", f"{location} requires a {kind} reference")
            return False
        valid = isinstance(value, str) and self.registry.get(value) == kind
        self.check(valid, "unsupported_evidence_reference", f"{location} does not reference a registered {kind} ID")
        return valid

    def validate_reference_list(self, value: Any, kind: str, location: str) -> bool:
        if not isinstance(value, list):
            self.check(False, "invalid_evidence_reference_list", f"{location} must be an array")
            return False
        valid = True
        for index, item in enumerate(value):
            valid = self.validate_reference(item, kind, f"{location}[{index}]") and valid
        return valid

    def walk_references(self, value: Any, location: str = "$") -> None:
        if not isinstance(value, dict):
            return
        for key, child in value.items():
            path = f"{location}.{key}"
            if key in SOURCE_REFERENCE_KEYS:
                if _present(child):
                    self.validate_reference(child, "source", path)
            elif key in SOURCE_LIST_REFERENCE_KEYS:
                self.validate_reference_list(child, "source", path)
            elif key == "rights_receipt_id" and _present(child):
                self.validate_reference(child, "rights", path)
            elif key == "cell_context_id" and _present(child):
                self.validate_reference(child, "context", path)
            if isinstance(child, dict):
                self.walk_references(child, path)
            elif isinstance(child, list) and key not in SOURCE_LIST_REFERENCE_KEYS:
                for index, item in enumerate(child):
                    if isinstance(item, dict):
                        self.walk_references(item, f"{path}[{index}]")

    def validate_gate_evidence(self) -> None:
        gates = self.receipt.get("gate_results", [])
        if isinstance(gates, list):
            for index, gate in enumerate(gates):
                if isinstance(gate, dict):
                    refs = gate.get("evidence_references", [])
                    if not isinstance(refs, list):
                        self.check(False, "invalid_evidence_reference_list", f"gate_results[{index}].evidence_references must be an array")
                    else:
                        for ref_index, ref in enumerate(refs):
                            self.validate_any_reference(ref, f"gate_results[{index}].evidence_references[{ref_index}]")
        decision = self.section("acquisition_decision")
        refs = decision.get("evidence_references", [])
        if not isinstance(refs, list):
            self.check(False, "invalid_evidence_reference_list", "acquisition_decision.evidence_references must be an array")
        else:
            self.check(bool(refs), "missing_decision_evidence", "The acquisition decision requires evidence references")
            for index, ref in enumerate(refs):
                self.validate_any_reference(ref, f"acquisition_decision.evidence_references[{index}]")

    def validate_any_reference(self, value: Any, location: str) -> bool:
        valid = isinstance(value, str) and value in self.registry
        self.check(valid, "unsupported_evidence_reference", f"{location} is not a registered evidence ID")
        return valid

    def derive_provenance(self) -> bool:
        section = self.section("provenance_integrity")
        required_true = (
            "all_original_files_byte_counted_and_hashed",
            "source_relationships_complete",
            "plate_and_well_maps_linked",
            "raw_to_processed_lineage_complete",
            "duplicate_records_identified_without_inflating_biological_n",
            "missing_fields_and_failed_gates_recorded",
            "existing_q0q1_sources_unchanged",
            "m0_m1_and_historical_seals_unchanged",
        )
        transformations = section.get("transformation_records")
        transformations_complete = isinstance(transformations, list) and bool(transformations)
        if transformations_complete:
            for record in transformations:
                if not isinstance(record, dict) or not _all_present(record, ("transformation_id", "software_versions", "executed_at", "operator", "settings")):
                    transformations_complete = False
                    break
        complete = (
            bool(self.receipt.get("source_files"))
            and self.source_integrity_ok
            and self.spec_binding_ok
            and _all_true(section, required_true)
            and transformations_complete
            and _present(section.get("complete_exclusions_log_source_id"))
        )
        self.derived["provenance_integrity"] = "passed" if complete else "failed"
        self.check(section.get("provenance_status") == self.derived["provenance_integrity"], "section_status_mismatch", "provenance_status disagrees with derived provenance completeness")
        return complete

    def derive_rights(self) -> bool:
        section = self.section("rights_assessment")
        complete = True
        for list_name, artifact_class in RIGHTS_LISTS.items():
            records = section.get(list_name)
            if not isinstance(records, list) or not records:
                complete = False
                continue
            for record in records:
                if not isinstance(record, dict):
                    complete = False
                    continue
                core_rights = all(record.get(field) == "permitted" for field in ("storage", "processing", "derivative_model_training"))
                redistribution = record.get("redistribution") in {"permitted", "restricted"}
                metadata = _all_present(record, ("rights_receipt_id", "source_ids", "terms_document_source_ids", "privacy_or_consent_scope", "rights_holder_or_custodian", "permission_evidence"))
                if record.get("artifact_class") != artifact_class or not core_rights or not redistribution or not metadata:
                    complete = False
        boundaries = (
            section.get("publication_readability_treated_as_training_permission") is False
            and section.get("prior_article_rights_extended_to_new_data_without_evidence") is False
            and section.get("unresolved_rights_fail_closed") is True
        )
        complete = complete and boundaries
        self.derived["intended_use_rights"] = "passed" if complete else "failed"
        overall = section.get("overall_status")
        self.check(
            overall == "permitted" if complete else overall in {"unknown", "restricted"},
            "section_status_mismatch",
            "rights_assessment.overall_status disagrees with derived rights completeness",
        )
        return complete

    def primary_contexts(self) -> list[dict[str, Any]]:
        contexts = self.receipt.get("biological_contexts", [])
        if not isinstance(contexts, list):
            return []
        return [c for c in contexts if isinstance(c, dict) and c.get("context_role") in {"v777l_target", "targeted_wt_control"}]

    def context_identity_complete(self, context: dict[str, Any]) -> bool:
        required = (
            "cell_context_id", "context_role", "reported_label", "parental_line", "supplier",
            "derivation_laboratory", "targeting_campaign", "clone_id", "clone_to_assay_mapping",
            "independent_culture_ids", "parental_str_evidence", "derivative_str_evidence",
            "mycoplasma_method", "mycoplasma_test_date", "transcript_accession_version",
            "protein_accession_version", "complete_assayed_sequence_source_id",
            "complete_assayed_sequence_sha256", "full_variant_list", "full_haplotype",
            "phasing_status", "phasing_limitations", "zygosity", "engineering_method",
            "targeting_vector", "targeted_locus", "selection_cassette_history",
            "exact_post_cre_residual_sequence", "expression_vector", "expression_context",
            "transgene_or_copy_state", "tags_or_truncations", "PIK3CA_allele_state",
            "complete_background_status",
        )
        complete = _all_present(context, required)
        sequence_length = context.get("sequence_length")
        complete = complete and isinstance(sequence_length, int) and not isinstance(sequence_length, bool) and sequence_length > 0
        complete = complete and isinstance(context.get("complete_assayed_sequence_sha256"), str) and bool(SHA256_RE.fullmatch(context["complete_assayed_sequence_sha256"]))
        complete = complete and _string(context.get("parental_line")) == "mcf-10a"
        complete = complete and "negative" in _string(context.get("mycoplasma_result"))
        complete = complete and "complete" in _string(context.get("complete_background_status"))
        if context.get("context_role") == "v777l_target":
            variants = json.dumps(context.get("full_variant_list", []), ensure_ascii=False).casefold()
            complete = complete and ("v777l" in variants or "c.2329g>t" in variants)
            complete = complete and "heterozyg" in _string(context.get("zygosity"))
            pik3ca = _string(context.get("PIK3CA_allele_state"))
            if "e545k" in pik3ca and not any(negation in pik3ca for negation in ("no engineered", "no e545k", "not engineered", "wild-type")):
                complete = False
        return bool(complete)

    def context_culture_complete(self, context: dict[str, Any]) -> bool:
        egf = context.get("egf_value")
        return bool(
            _string(context.get("parental_line")) == "mcf-10a"
            and context.get("expression_context") == "endogenous_not_cdna_overexpression"
            and _string(context.get("culture_dimension")) == "2d"
            and _string(context.get("assay_medium_base")) == "dmem/f12 1:1"
            and _string(context.get("assay_serum")) == "1% charcoal/dextran-stripped fbs"
            and isinstance(egf, (int, float)) and not isinstance(egf, bool) and math.isfinite(egf) and egf == 0.2
            and _string(context.get("egf_units")) == "ng/ml"
            and _string(context.get("treatment")) == "untreated"
        )

    def derive_contexts(self) -> tuple[bool, bool]:
        contexts = self.primary_contexts()
        targets = [c for c in contexts if c.get("context_role") == "v777l_target"]
        controls = [c for c in contexts if c.get("context_role") == "targeted_wt_control"]
        identity_complete = bool(targets and controls)
        culture_complete = bool(targets and controls)
        for context in contexts:
            identity = self.context_identity_complete(context)
            culture = self.context_culture_complete(context)
            identity_complete = identity_complete and identity
            culture_complete = culture_complete and culture
            self.check(context.get("exact_identity_status") == ("passed" if identity else "failed"), "section_status_mismatch", f"exact_identity_status disagrees for {context.get('cell_context_id')}")
            self.check(context.get("culture_context_status") == ("passed" if culture else "failed"), "section_status_mismatch", f"culture_context_status disagrees for {context.get('cell_context_id')}")
        if targets and controls:
            identity_complete = identity_complete and all(t.get("targeting_campaign") == controls[0].get("targeting_campaign") for t in targets)
            culture_complete = culture_complete and all(t.get("clone_id") != controls[0].get("clone_id") for t in targets)
        self.derived["exact_biological_identity"] = "passed" if identity_complete else "failed"
        self.derived["culture_context_match"] = "passed" if culture_complete else "failed"
        return identity_complete, culture_complete

    def sister_groups(self) -> list[dict[str, Any]]:
        groups = self.section("replicate_linkage").get("sister_well_groups", [])
        return [g for g in groups if isinstance(g, dict)] if isinstance(groups, list) else []

    def derive_linkage(self) -> bool:
        section = self.section("replicate_linkage")
        groups = self.sister_groups()
        contexts = {c.get("cell_context_id"): c for c in self.primary_contexts()}
        declared_times = _number_list(section.get("observed_timepoints_hours"))
        unique_times = sorted(set(declared_times))
        batches = {g.get("biological_batch_id") for g in groups if _present(g.get("biological_batch_id"))}
        group_complete = True
        coverage: set[tuple[Any, float, Any]] = set()
        for group in groups:
            context = contexts.get(group.get("cell_context_id"))
            time_values = _number_list([group.get("time_hours")])
            required = (
                "sister_well_group_id", "cell_context_id", "clone_id", "biological_batch_id",
                "biological_replicate_id", "independent_culture_id", "control_group_id",
                "time_zero_definition", "plate_ids", "molecular_lysate_well_ids",
                "viable_count_well_ids", "technical_replicate_ids", "randomized_well_layout_source_id",
            )
            complete = context is not None and _all_present(group, required) and bool(time_values) and time_values[0] > 0
            complete = complete and group.get("technical_wells_nested") is True and group.get("shared_culture_and_condition_verified") is True
            if context is not None:
                complete = complete and group.get("clone_id") == context.get("clone_id")
                culture_ids = context.get("independent_culture_ids")
                complete = complete and isinstance(culture_ids, list) and group.get("independent_culture_id") in culture_ids
                coverage.add((group.get("biological_batch_id"), time_values[0] if time_values else None, context.get("context_role")))
            group_complete = group_complete and complete
        expected_coverage = {(batch, time, role) for batch in batches for time in unique_times for role in ("v777l_target", "targeted_wt_control")}
        batch_count = section.get("independent_biological_batch_count")
        time_count = section.get("informative_post_baseline_timepoint_count")
        declared_counts_match = (
            isinstance(batch_count, int) and not isinstance(batch_count, bool) and batch_count == len(batches)
            and isinstance(time_count, int) and not isinstance(time_count, bool) and time_count == len(unique_times)
        )
        batch_dates = section.get("independent_batch_dates_or_inocula")
        batch_dates_complete = isinstance(batch_dates, list) and len(batch_dates) >= len(batches)
        complete = (
            len(batches) >= 3 and len(unique_times) >= 4 and all(time > 0 for time in unique_times)
            and len(groups) >= len(expected_coverage) and expected_coverage.issubset(coverage)
            and group_complete and declared_counts_match
            and _all_present(section, ("biological_batch_definition", "independent_batch_dates_or_inocula", "time_zero_definition", "plate_layout_source_ids"))
            and batch_dates_complete
            and _all_true(section, ("technical_wells_nested_within_biological_batches", "common_initial_count_verified", "seeded_and_measured_baseline_distinguished", "randomized_well_positions", "matched_target_and_control_within_each_batch"))
            and section.get("unlinked_molecular_observation_ids") == []
            and section.get("unlinked_count_observation_ids") == []
        )
        self.derived["replicate_linkage"] = "passed" if complete else "failed"
        self.check(section.get("linkage_status") == self.derived["replicate_linkage"], "section_status_mismatch", "linkage_status disagrees with derived linkage completeness")
        return bool(complete)

    def derive_molecular(self) -> bool:
        section = self.section("molecular_package")
        required_sources = (
            "observation_table_source_id", "raw_uncropped_image_source_ids",
            "image_acquisition_metadata_source_ids", "complete_lane_map_source_ids",
            "raw_densitometry_output_source_ids",
        )
        required_true = (
            "pY1248_target_verified", "total_HER2_same_lysate_verified",
            "lane_or_reprobing_relationship_retained", "loading_control_retained",
            "raw_pY1248_and_total_HER2_intensities_available", "raw_numerator_and_denominator_retained",
            "background_correction_retained", "normalization_group_ids_retained", "control_scaling_retained",
            "all_exposures_retained", "linear_range_evidence_available", "saturation_and_censoring_flags_retained",
            "molecular_weight_and_band_identity_retained", "removed_or_cropped_lanes_and_reasons_retained",
            "matched_wt_reference_present", "negative_control_present", "positive_control_present",
            "biological_and_technical_replicates_resolved", "measurement_uncertainty_available",
            "repeatability_evidence_available", "source_compatible_48_hour_harvest_present",
            "relative_endpoint_not_absolute_kinase_rate_acknowledged",
        )
        antibodies = section.get("antibodies")
        antibodies_complete = isinstance(antibodies, list) and len(antibodies) >= 3
        targets: list[str] = []
        if isinstance(antibodies, list):
            for antibody in antibodies:
                if not isinstance(antibody, dict) or not _all_present(antibody, ("antibody_id", "target", "supplier", "catalog", "host", "lot", "dilution", "validation_evidence_source_id")):
                    antibodies_complete = False
                elif isinstance(antibody.get("target"), str):
                    targets.append(f"{antibody.get('target', '')} {antibody.get('phosphosite', '')}".casefold())
        target_text = " ".join(targets)
        target_coverage = "1248" in target_text and "total" in target_text and "her2" in target_text and any(name in target_text for name in ("gapdh", "loading", "actin", "tubulin"))
        complete = (
            _all_present(section, required_sources)
            and _all_present(section, ("normalization_formula",))
            and _all_true(section, required_true)
            and antibodies_complete and target_coverage
            and bool(_number_list(section.get("molecular_timepoints_hours")))
        )
        self.derived["molecular_evidence"] = "passed" if complete else "failed"
        self.check(section.get("molecular_evidence_status") == self.derived["molecular_evidence"], "section_status_mismatch", "molecular_evidence_status disagrees with derived molecular completeness")
        return bool(complete)

    def derive_cellular(self) -> bool:
        section = self.section("cellular_package")
        required_true = (
            "absolute_viable_counts_per_well_available", "initial_seeded_count_retained",
            "measured_baseline_count_retained", "actual_times_in_hours_retained",
            "sample_and_suspension_volumes_retained", "dilution_factors_retained",
            "repeated_count_relationships_retained", "segmentation_settings_retained",
            "confluence_and_saturation_retained", "detection_limits_and_censoring_retained",
            "zero_and_negative_findings_retained", "excluded_wells_and_reasons_retained",
            "molecular_sister_well_linkage_complete", "net_growth_not_split_into_proliferation_and_death",
        )
        required_present = (
            "observation_table_source_id", "raw_instrument_output_source_ids", "count_units",
            "count_method", "instrument_and_settings", "calibration_and_qc_source_ids",
            "viability_definition", "live_dead_discrimination_method", "relative_count_normalization_formula",
        )
        count_equivalent_ok = section.get("count_equivalent_used") is False or (
            section.get("count_equivalent_used") is True and section.get("same_context_count_equivalent_calibration") is True
        )
        molecular_times = set(_number_list(self.section("molecular_package").get("molecular_timepoints_hours")))
        count_times = set(_number_list(self.section("replicate_linkage").get("observed_timepoints_hours")))
        longitudinal_molecular_ok = bool(count_times) and count_times.issubset(molecular_times)
        complete = (
            _all_present(section, required_present) and _all_true(section, required_true)
            and section.get("absolute_counts_reduced_to_fold_change_only") is False
            and count_equivalent_ok and longitudinal_molecular_ok
        )
        self.derived["longitudinal_viable_counts"] = "passed" if complete else "failed"
        self.check(section.get("longitudinal_count_status") == self.derived["longitudinal_viable_counts"], "section_status_mismatch", "longitudinal_count_status disagrees with derived cellular completeness")
        return bool(complete)

    def derive_death(self) -> str:
        section = self.section("death_package")
        requested = section.get("separate_rate_estimation_requested")
        if requested is False:
            status = "not_applicable"
        else:
            required_true = (
                "death_time_course_present", "per_well_counts_or_fractions_available",
                "denominators_and_units_retained", "gates_compensation_segmentation_and_thresholds_retained",
                "controls_retained", "analyst_and_software_versions_retained",
                "biological_and_technical_replicates_resolved", "actual_times_in_hours_retained",
                "measurement_uncertainty_available", "qc_and_exclusions_retained",
                "same_batch_clone_condition_sister_group_and_time_verified", "compatible_with_viable_count_definition",
            )
            sister_wells_linked = bool(self.sister_groups()) and all(bool(group.get("death_assay_well_ids")) for group in self.sister_groups())
            complete = (
                requested is True
                and _all_present(section, ("observation_table_source_id", "assay_type", "marker_and_detection_method", "raw_native_output_source_ids"))
                and _all_true(section, required_true)
                and section.get("single_endpoint_misrepresented_as_time_course") is False
                and sister_wells_linked
            )
            status = "passed" if complete else "failed"
        self.derived["separate_rate_evidence"] = status
        self.check(section.get("separate_rate_evidence_status") == status, "section_status_mismatch", "separate_rate_evidence_status disagrees with derived death-evidence completeness")
        return status

    def validate_gates(self) -> None:
        gates = self.receipt.get("gate_results")
        if not isinstance(gates, list):
            self.check(False, "invalid_gate_results", "gate_results must be an array")
            return
        by_id: dict[str, dict[str, Any]] = {}
        for index, gate in enumerate(gates):
            if not isinstance(gate, dict):
                self.check(False, "invalid_gate_record", f"gate_results[{index}] must be an object")
                continue
            gate_id = gate.get("gate_id")
            if gate_id in by_id:
                self.check(False, "duplicate_gate", f"Duplicate gate {gate_id}")
            if isinstance(gate_id, str):
                by_id[gate_id] = gate
        self.check(set(by_id) == set(GATE_IDS) and len(gates) == len(GATE_IDS), "gate_set_mismatch", "gate_results must contain each required gate exactly once")
        death_requested = self.section("death_package").get("separate_rate_estimation_requested")
        for gate_id in GATE_IDS:
            gate = by_id.get(gate_id)
            if gate is None:
                continue
            declared = gate.get("status")
            derived = self.derived.get(gate_id)
            self.check(declared != "not_evaluated", "gate_not_evaluated", f"{gate_id} remains not_evaluated in a completed receipt")
            self.check(declared == derived, "stale_gate_status", f"{gate_id} declares {declared}, derived status is {derived}")
            if declared == "not_applicable":
                self.check(gate_id == "separate_rate_evidence" and death_requested is False, "invalid_not_applicable", f"not_applicable is invalid for {gate_id}")
            refs = gate.get("evidence_references")
            if declared == "passed":
                self.check(isinstance(refs, list) and bool(refs), "missing_gate_evidence", f"Passed gate {gate_id} requires evidence references")
                self.check(gate.get("missing_fields") == [], "stale_gate_missing_fields", f"Passed gate {gate_id} cannot retain missing_fields")
                self.check(gate.get("failure_reasons") == [], "stale_gate_failure_reasons", f"Passed gate {gate_id} cannot retain failure_reasons")
            elif declared == "failed":
                self.check(isinstance(gate.get("failure_reasons"), list) and bool(gate.get("failure_reasons")), "missing_gate_failure_reason", f"Failed gate {gate_id} requires explicit failure_reasons")

    def validate_decision(self) -> None:
        decision = self.section("acquisition_decision")
        allowed: list[str] = []
        for gate_id, label in EARLY_FAILURE_LABELS.items():
            if self.derived.get(gate_id) != "passed":
                allowed = [label]
                break
        if not allowed and self.derived.get("molecular_evidence") != "passed":
            allowed = ["metadata_only_insufficient", "insufficient_for_q2_review"]
        if not allowed and self.derived.get("longitudinal_viable_counts") != "passed":
            allowed = ["candidate_for_q2_review", "insufficient_for_q3_review"]
        if not allowed:
            allowed = ["candidate_for_q3_review"]
        self.allowed_labels = allowed
        self.check(decision.get("acquisition_label") in allowed, "acquisition_label_mismatch", f"acquisition_label must be one of {allowed}")
        q3_ready = all(self.derived.get(gate_id) == "passed" for gate_id in MANDATORY_Q3_GATES)
        if not q3_ready:
            rate_label = "not_applicable"
        elif self.derived.get("separate_rate_evidence") == "passed" and self.section("death_package").get("separate_rate_estimation_requested") is True:
            rate_label = "separate_rate_evidence_ready_for_review"
        else:
            rate_label = "net_growth_only"
        self.expected_rate_label = rate_label
        self.check(decision.get("rate_evidence_label") == rate_label, "rate_evidence_label_mismatch", f"rate_evidence_label must be {rate_label}")
        self.check(_present(decision.get("decision_rationale")), "missing_decision_rationale", "decision_rationale is required")
        exact_values = {
            "candidate_label_does_not_qualify_q2_or_q3": True,
            "q2_q3_authorized": False,
            "q2_q3_started": False,
            "scientific_qualification": "unqualified",
            "eligible_for_activity_fit": False,
            "eligible_for_cell_rate_fit": False,
            "m1_integration_or_promotion": "not_performed",
            "patient_genotype_verified": False,
            "ISPY1_transfer": "prohibited",
            "patient_specific_effect_claimed": False,
            "tissue_prediction_validated": False,
            "clinical_release": False,
        }
        for field, expected in exact_values.items():
            self.check(decision.get(field) == expected, "decision_boundary_violation", f"acquisition_decision.{field} must be {expected!r}")

    def verify_unchanged(self) -> None:
        unchanged = True
        for path, before in list(self.snapshots.items()):
            try:
                after = _stream_sha256(path)
            except (OSError, ValueError) as exc:
                self.check(False, "read_only_verification_failed", f"Could not rehash {path}: {exc}")
                unchanged = False
                continue
            if after != before:
                self.check(False, "input_changed_during_validation", f"Input changed during validation: {path}")
                unchanged = False
        self.read_only_verified = unchanged

    def run(self) -> dict[str, Any]:
        self.scan_forbidden(self.receipt)
        self.validate_scope_and_submission()
        self.validate_sources()
        self.collect_registry()
        self.walk_references(self.receipt)
        self.validate_gate_evidence()
        self.derive_provenance()
        self.derive_rights()
        self.derive_contexts()
        self.derive_linkage()
        self.derive_molecular()
        self.derive_cellular()
        self.derive_death()
        self.validate_gates()
        self.validate_decision()
        self.verify_unchanged()
        return {
            "valid": not self.errors,
            "checks_total": self.checks_total,
            "checks_passed": self.checks_total - len(self.errors),
            "checks_failed": len(self.errors),
            "errors": self.errors,
            "derived_gate_statuses": self.derived,
            "allowed_acquisition_labels": self.allowed_labels,
            "expected_rate_evidence_label": self.expected_rate_label,
            "read_only_verified": self.read_only_verified,
            "observation_contents_parsed": False,
            "scientific_qualification": "unqualified",
            "q2_q3_authorized": False,
            "clinical_release": False,
        }


def validate_receipt(
    receipt: dict[str, Any],
    receipt_path: str | Path | None = None,
    workspace_root: str | Path | None = None,
) -> dict[str, Any]:
    """Validate metadata and evidence declarations without executing any science."""
    if not isinstance(receipt, dict):
        return {
            "valid": False,
            "errors": [{"code": "invalid_receipt_root", "message": "Receipt must be a JSON object"}],
            "observation_contents_parsed": False,
            "scientific_qualification": "unqualified",
            "q2_q3_authorized": False,
            "clinical_release": False,
        }
    return ReceiptValidator(receipt, receipt_path, workspace_root).run()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", help="Path to a completed acquisition-receipt.json")
    parser.add_argument("--workspace-root", default=str(Path.cwd()), help="Workspace root containing the release")
    args = parser.parse_args(argv)
    try:
        receipt = load_receipt(args.receipt)
        result = validate_receipt(receipt, args.receipt, args.workspace_root)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        result = {
            "valid": False,
            "errors": [{"code": "receipt_load_failed", "message": str(exc)}],
            "observation_contents_parsed": False,
            "scientific_qualification": "unqualified",
            "q2_q3_authorized": False,
            "clinical_release": False,
        }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
