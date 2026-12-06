from copy import deepcopy
from onkorag.development.specialist_artifacts import assess_artifact


def attach_sequence_simulation(runtime, patch):
    if not isinstance(runtime, dict):
        raise ValueError("runtime must be a dict")
    if not isinstance(patch, dict):
        raise ValueError("patch must be a dict")
    assessment = assess_artifact("field_patch", patch)
    if not isinstance(assessment, dict):
        raise ValueError("field patch assessment must be a dict")
    if assessment.get("status") != "ready":
        raise ValueError("field patch is not ready")
    blocked_fields = patch.get("blocked_fields")
    if blocked_fields is not None:
        if not isinstance(blocked_fields, list):
            raise ValueError("blocked_fields must be a list")
        seen = []
        for item in blocked_fields:
            if not isinstance(item, str):
                raise ValueError("blocked_fields entries must be strings")
            if item == "":
                raise ValueError("blocked_fields entries must be nonempty")
            if item in seen:
                raise ValueError("blocked_fields entries must be unique")
            seen.append(item)
    copied_runtime = deepcopy(runtime)
    if blocked_fields is None:
        copied_blocked = []
    else:
        copied_blocked = deepcopy(blocked_fields)
    simulation = {
        "status": "assumption_ensemble",
        "scope": "toy_runtime_only",
        "patient_fact": False,
        "provenance": "simulation_assumption",
        "case_id": patch.get("case_id"),
        "fields": deepcopy(patch.get("fields")),
        "blocked_fields": copied_blocked,
        "uncertainty": deepcopy(patch.get("uncertainty")),
    }
    copied_runtime["sequence_simulation"] = simulation
    return copied_runtime


def attach_sequence_simulations(runtime, patches):
    if not isinstance(runtime, dict):
        raise ValueError("runtime must be a dict")
    if not isinstance(patches, list):
        raise ValueError("patches must be a list")
    if len(patches) == 0:
        raise ValueError("patches must be nonempty")
    case_id = None
    seen_targets = []
    rows = []
    for patch in patches:
        if not isinstance(patch, dict):
            raise ValueError("patch must be a dict")
        assessment = assess_artifact("field_patch", patch)
        if not isinstance(assessment, dict):
            raise ValueError("field patch assessment must be a dict")
        if assessment.get("status") != "ready":
            raise ValueError("field patch is not ready")
        target = patch.get("target")
        if not isinstance(target, dict):
            raise ValueError("target must be a dict")
        target_keys = list(target.keys())
        if len(target_keys) != 2:
            raise ValueError("target must have exactly gene and transcript_id")
        if "gene" not in target_keys:
            raise ValueError("target must have exactly gene and transcript_id")
        if "transcript_id" not in target_keys:
            raise ValueError("target must have exactly gene and transcript_id")
        gene = target.get("gene")
        transcript_id = target.get("transcript_id")
        if not isinstance(gene, str):
            raise ValueError("target gene must be a string")
        if not isinstance(transcript_id, str):
            raise ValueError("target transcript_id must be a string")
        if gene == "":
            raise ValueError("target gene must be nonempty")
        if transcript_id == "":
            raise ValueError("target transcript_id must be nonempty")
        if gene != gene.strip():
            raise ValueError("target gene must not have surrounding whitespace")
        if transcript_id != transcript_id.strip():
            raise ValueError("target transcript_id must not have surrounding whitespace")
        patch_case_id = patch.get("case_id")
        if not isinstance(patch_case_id, str):
            raise ValueError("case_id must be a string")
        if patch_case_id == "":
            raise ValueError("case_id must be nonempty")
        if case_id is None:
            case_id = patch_case_id
        elif patch_case_id != case_id:
            raise ValueError("all patches must share the same case_id")
        target_pair = [gene, transcript_id]
        if target_pair in seen_targets:
            raise ValueError("duplicate gene/transcript_id target pairs are not allowed")
        seen_targets.append(target_pair)
        blocked_fields = patch.get("blocked_fields")
        if blocked_fields is not None:
            if not isinstance(blocked_fields, list):
                raise ValueError("blocked_fields must be a list")
            seen_blocked = []
            for item in blocked_fields:
                if not isinstance(item, str):
                    raise ValueError("blocked_fields entries must be strings")
                if item == "":
                    raise ValueError("blocked_fields entries must be nonempty")
                if item in seen_blocked:
                    raise ValueError("blocked_fields entries must be unique")
                seen_blocked.append(item)
        if blocked_fields is None:
            copied_blocked = []
        else:
            copied_blocked = deepcopy(blocked_fields)
        row = {
            "status": "assumption_ensemble",
            "scope": "toy_runtime_only",
            "patient_fact": False,
            "provenance": "simulation_assumption",
            "case_id": patch_case_id,
            "target": deepcopy(target),
            "fields": deepcopy(patch.get("fields")),
            "blocked_fields": copied_blocked,
            "uncertainty": deepcopy(patch.get("uncertainty")),
        }
        rows.append(row)
    copied_runtime = deepcopy(runtime)
    copied_runtime["sequence_simulations"] = rows
    return copied_runtime
