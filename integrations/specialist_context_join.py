from copy import deepcopy
from datetime import date
import re


def _is_nonempty_clean_string(value):
    if not isinstance(value, str):
        return False
    if value == "":
        return False
    if value.strip() != value:
        return False
    return True


def _is_valid_decision_date(value):
    if not isinstance(value, str):
        return False
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_valid_input_hash(value):
    if not isinstance(value, str):
        return False
    if re.fullmatch(r"[0-9a-fA-F]{64}", value) is None:
        return False
    return True


def _blocked(missing_kinds, ambiguous_kinds, issues):
    return {
        "status": "blocked",
        "missing_kinds": list(missing_kinds),
        "ambiguous_kinds": list(ambiguous_kinds),
        "issues": list(issues),
    }


def _validate_payload_fields(payload, kind):
    prefix = "invalid_" + kind + "_payload:"
    if not isinstance(payload, dict):
        return prefix + "payload"
    if "population" not in payload:
        return prefix + "population"
    if payload.get("population") != "breast":
        return prefix + "population"
    if "provenance" not in payload:
        return prefix + "provenance"
    if not _is_nonempty_clean_string(payload.get("provenance")):
        return prefix + "provenance"
    if "uncertainty" not in payload:
        return prefix + "uncertainty"
    if not isinstance(payload.get("uncertainty"), dict):
        return prefix + "uncertainty"
    if "context" not in payload:
        return prefix + "context"
    if not isinstance(payload.get("context"), dict):
        return prefix + "context"
    if kind == "structure":
        if "structure_kind" not in payload:
            return prefix + "structure_kind"
        if payload.get("structure_kind") not in ("reference", "mutant_prediction", "experimental"):
            return prefix + "structure_kind"
    return None


def _validate_context_fields(context, kind):
    prefix = "invalid_" + kind + "_context:"
    if not isinstance(context, dict):
        return prefix + "context"
    expected = ["case_id", "target_id", "drug_id", "decision_date", "input_hash"]
    if len(context.keys()) != len(expected):
        for field in expected:
            if field not in context:
                return prefix + field
        return prefix + "context"
    for field in expected:
        if field not in context:
            return prefix + field
    if not _is_nonempty_clean_string(context.get("case_id")):
        return prefix + "case_id"
    if not _is_nonempty_clean_string(context.get("target_id")):
        return prefix + "target_id"
    if not _is_nonempty_clean_string(context.get("drug_id")):
        return prefix + "drug_id"
    if not _is_valid_decision_date(context.get("decision_date")):
        return prefix + "decision_date"
    if not _is_valid_input_hash(context.get("input_hash")):
        return prefix + "input_hash"
    return None


def match_drug_interaction_inputs(messages, case_id):
    if not isinstance(messages, list):
        raise ValueError("messages must be a list")
    for message in messages:
        if not isinstance(message, dict):
            raise ValueError("each message must be a dict")
    if not _is_nonempty_clean_string(case_id):
        raise ValueError("case_id must be a nonempty string without surrounding whitespace")

    structure_payloads = []
    study_payloads = []
    for message in messages:
        kind = message.get("kind")
        if kind == "structure":
            structure_payloads.append(message.get("payload"))
        elif kind == "study":
            study_payloads.append(message.get("payload"))

    missing_kinds = []
    ambiguous_kinds = []
    if len(structure_payloads) == 0:
        missing_kinds.append("structure")
    elif len(structure_payloads) > 1:
        ambiguous_kinds.append("structure")
    if len(study_payloads) == 0:
        missing_kinds.append("study")
    elif len(study_payloads) > 1:
        ambiguous_kinds.append("study")

    if len(missing_kinds) > 0 or len(ambiguous_kinds) > 0:
        return _blocked(missing_kinds, ambiguous_kinds, [])

    structure_payload = structure_payloads[0]
    study_payload = study_payloads[0]

    structure_field_issue = _validate_payload_fields(structure_payload, "structure")
    if structure_field_issue is not None:
        return _blocked([], [], [structure_field_issue])

    study_field_issue = _validate_payload_fields(study_payload, "study")
    if study_field_issue is not None:
        return _blocked([], [], [study_field_issue])

    structure_context = structure_payload.get("context")
    study_context = study_payload.get("context")

    structure_context_issue = _validate_context_fields(structure_context, "structure")
    if structure_context_issue is not None:
        return _blocked([], [], [structure_context_issue])

    study_context_issue = _validate_context_fields(study_context, "study")
    if study_context_issue is not None:
        return _blocked([], [], [study_context_issue])

    if structure_context.get("case_id") != case_id:
        return _blocked([], [], ["invalid_structure_context:case_id"])
    if study_context.get("case_id") != case_id:
        return _blocked([], [], ["invalid_study_context:case_id"])

    field_order = ["case_id", "target_id", "drug_id", "decision_date", "input_hash"]
    for field in field_order:
        if structure_context.get(field) != study_context.get(field):
            return _blocked([], [], ["context_mismatch:" + field])

    shared_context = deepcopy(structure_context)
    inputs = {
        "structure": deepcopy(structure_payload),
        "study": deepcopy(study_payload),
    }

    interpretation = (
        "Compatibility of structure and study inputs is limited to identity and input context only. "
        "It does not establish binding, exposure, efficacy, toxicity, or a patient-specific mutant fold. "
        "No prediction, docking, or simulation was run or authorized."
    )

    return {
        "status": "ready",
        "context": shared_context,
        "inputs": inputs,
        "compatibility_scope": "identity_and_input_context_only",
        "binding_established": False,
        "patient_benefit_established": False,
        "interpretation": interpretation,
    }
