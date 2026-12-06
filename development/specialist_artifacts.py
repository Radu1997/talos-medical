def _is_nonempty_string(value):
    return isinstance(value, str) and value.strip() != ""


def _is_present(value):
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, tuple, dict)):
        return len(value) > 0
    return True


def _is_int_exact_two(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, int):
        return False
    return value == 2


def _check_required(data, fields, missing):
    for field in fields:
        if not _is_present(data.get(field)):
            missing.append(field)


def _validate_structure(data, missing, errors):
    fields = [
        "assembly",
        "transcript_id",
        "protein_sequence",
        "residue_map",
        "structure_path",
        "structure_kind",
        "uncertainty",
    ]
    _check_required(data, fields, missing)
    kind = data.get("structure_kind")
    if _is_present(kind):
        allowed = ["reference", "mutant_prediction", "experimental"]
        if not isinstance(kind, str) or kind not in allowed:
            errors.append("structure_kind must be one of reference, mutant_prediction, experimental")


def _validate_study(data, missing, errors):
    fields = [
        "hypothesis",
        "cohort_ids",
        "endpoint",
        "time_origin",
        "analysis",
        "interpretation",
        "uncertainty",
    ]
    _check_required(data, fields, missing)


def _validate_interaction(data, missing, errors):
    fields = [
        "target_id",
        "ligand_smiles",
        "structure_id",
        "affinity",
        "exposure",
        "uncertainty",
    ]
    _check_required(data, fields, missing)


def _validate_candidate_feedback(data, missing, errors):
    fields = [
        "candidate_smiles",
        "parent_smiles",
        "edit",
        "scores",
        "route_status",
        "uncertainty",
        "evidence_level",
    ]
    _check_required(data, fields, missing)
    level = data.get("evidence_level")
    if _is_present(level):
        if not isinstance(level, str) or level != "hypothesis":
            errors.append("evidence_level must be hypothesis")


def _validate_cohort(data, missing, errors):
    fields = [
        "patient_ids",
        "lineage_split",
        "rule_versions",
        "validation",
        "max_administered_therapies",
    ]
    _check_required(data, fields, missing)
    max_therapies = data.get("max_administered_therapies")
    if _is_present(max_therapies):
        if not _is_int_exact_two(max_therapies):
            errors.append("max_administered_therapies must be integer 2")
    validation = data.get("validation")
    if _is_present(validation):
        if not isinstance(validation, dict):
            errors.append("validation must be a dict")
        elif validation.get("passed") is not True:
            errors.append("validation passed must be True")


def _validate_field_patch(data, missing, errors):
    case_id = data.get("case_id")
    if not _is_present(case_id):
        missing.append("case_id")
    elif not _is_nonempty_string(case_id):
        errors.append("case_id must be a nonempty string")

    if "overwrite_existing" not in data:
        missing.append("overwrite_existing")
    else:
        overwrite = data.get("overwrite_existing")
        if overwrite is not False:
            errors.append("overwrite_existing must be exactly False")

    uncertainty = data.get("uncertainty")
    if not _is_present(uncertainty):
        missing.append("uncertainty")
    elif not isinstance(uncertainty, dict):
        errors.append("uncertainty must be a dict")

    fields = data.get("fields")
    if not _is_present(fields):
        missing.append("fields")
        return
    if not isinstance(fields, list):
        errors.append("fields must be a list")
        return

    allowed_sources = [
        "patient_measurement",
        "reference_database",
        "simulation_assumption",
    ]
    seen = []
    for row in fields:
        if not isinstance(row, dict):
            errors.append("field row must be a dict")
            continue

        name = row.get("field")
        if not _is_present(name):
            missing.append("field")
        elif not _is_nonempty_string(name):
            errors.append("field must be a nonempty string")
        else:
            if name in seen:
                errors.append("duplicate field name: " + name)
            else:
                seen.append(name)

        value = row.get("value")
        if not _is_present(value):
            missing.append("value")

        source_kind = row.get("source_kind")
        if not _is_present(source_kind):
            missing.append("source_kind")
        elif not isinstance(source_kind, str) or source_kind not in allowed_sources:
            errors.append(
                "source_kind must be one of patient_measurement, reference_database, simulation_assumption"
            )

        provenance = row.get("provenance")
        if not _is_present(provenance):
            missing.append("provenance")
        elif not isinstance(provenance, str) or provenance != source_kind:
            errors.append("provenance must equal source_kind")

        patient_fact = row.get("patient_fact")
        if "patient_fact" not in row:
            missing.append("patient_fact")
        elif not isinstance(patient_fact, bool):
            errors.append("patient_fact must be a bool")
        elif source_kind == "patient_measurement":
            if patient_fact is not True:
                errors.append("patient_measurement requires patient_fact True")
        elif source_kind == "reference_database" or source_kind == "simulation_assumption":
            if patient_fact is not False:
                errors.append("reference_database and simulation_assumption require patient_fact False")


def _validate_longitudinal_rule_set(data, missing, errors):
    _check_required(data, ["source_refs", "observation_catalog", "drug_effects", "progression_effects"], missing)
    if data.get("source_kind") != "public_corpus_aggregate":
        errors.append("source_kind must be public_corpus_aggregate")
    if data.get("reviewed") is not True:
        errors.append("reviewed must be exactly True")
    if data.get("patient_fact") is not False:
        errors.append("patient_fact must be exactly False")
    if data.get("fetch_during_patient_processing") is not False:
        errors.append("fetch_during_patient_processing must be exactly False")
    timestamp_count = data.get("timestamp_count")
    if isinstance(timestamp_count, bool) or not isinstance(timestamp_count, int) or timestamp_count != 10:
        errors.append("timestamp_count must be integer 10")
    indices = data.get("careplan_indices")
    if indices != [3, 7] or any(isinstance(value, bool) or not isinstance(value, int) for value in indices or []):
        errors.append("careplan_indices must be exactly [3, 7]")
    refs = data.get("source_refs")
    if not isinstance(refs, list):
        errors.append("source_refs must be a list")
    else:
        if not refs or any(not _is_nonempty_string(ref) or not ref.startswith("https://") for ref in refs):
            errors.append("source_refs must contain HTTPS references")
    observations = data.get("observation_catalog")
    if not isinstance(observations, list):
        errors.append("observation_catalog must be a list")
    else:
        if not observations:
            errors.append("observation_catalog must be nonempty")
        identities = set()
        code_units = {}
        for row in observations:
            if not isinstance(row, dict):
                errors.append("observation rule must be a dict")
                continue
            _check_required(row, ["system", "code", "display", "unit", "unit_code", "rule_id", "sample_size", "support_status", "provenance", "source_refs"], missing)
            system = row.get("system")
            code = row.get("code")
            unit_code = row.get("unit_code")
            if _is_nonempty_string(system) and _is_nonempty_string(code) and _is_nonempty_string(unit_code):
                identity = (system, code, unit_code)
                if identity in identities:
                    errors.append("duplicate observation code and unit")
                identities.add(identity)
                code_key = (system, code)
                previous_unit = code_units.get(code_key)
                if previous_unit is not None and previous_unit != unit_code:
                    errors.append("conflicting units for observation code")
                code_units[code_key] = unit_code
            lower = row.get("lower")
            upper = row.get("upper")
            if isinstance(lower, bool) or isinstance(upper, bool) or not isinstance(lower, (int, float)) or not isinstance(upper, (int, float)) or not -1000000000 < lower < upper < 1000000000:
                errors.append("observation bounds must be finite ordered numbers")
            sample_size = row.get("sample_size")
            if isinstance(sample_size, bool) or not isinstance(sample_size, int) or sample_size < 30:
                errors.append("observation sample_size must be integer at least 30")
            if row.get("support_status") != "supported":
                errors.append("observation support_status must be supported")
            if row.get("patient_fact") is not False:
                errors.append("observation patient_fact must be exactly False")
            if row.get("synthetic_only") is not True:
                errors.append("observation synthetic_only must be exactly True")
            if not _is_nonempty_string(row.get("provenance")):
                errors.append("observation provenance must be nonempty")
            row_refs = row.get("source_refs")
            if not isinstance(row_refs, list) or not row_refs or any(not _is_nonempty_string(ref) or not ref.startswith("https://") for ref in row_refs):
                errors.append("observation source_refs must contain HTTPS references")
            elif isinstance(refs, list) and any(ref not in refs for ref in row_refs):
                errors.append("observation source_refs must be declared by rule set")
    for field in ("drug_effects", "progression_effects"):
        value = data.get(field)
        if not isinstance(value, dict) or not value:
            errors.append(field + " must be a nonempty dict")


def assess_artifact(kind, data):
    missing = []
    errors = []

    if not isinstance(data, dict):
        errors.append("data must be a dict")
        return {"status": "blocked", "missing": missing, "errors": errors}

    population = data.get("population")
    if not _is_present(population):
        missing.append("population")
    elif not isinstance(population, str) or population.strip().casefold() != "breast":
        errors.append("population must be breast")

    provenance = data.get("provenance")
    if not _is_present(provenance):
        missing.append("provenance")
    elif not _is_nonempty_string(provenance):
        errors.append("provenance must be a nonempty string")

    evidence_refs = data.get("evidence_refs")
    if evidence_refs is not None:
        if not isinstance(evidence_refs, list):
            errors.append("evidence_refs must be a list")
        elif any(not _is_nonempty_string(ref) or ref.count("|") != 2
                 or any(part.strip() == "" for part in ref.split("|")) for ref in evidence_refs):
            errors.append("evidence_refs must be case|gene|hgvs strings")
        elif len(set(evidence_refs)) != len(evidence_refs):
            errors.append("evidence_refs must not contain duplicates")
        elif evidence_refs != sorted(evidence_refs):
            errors.append("evidence_refs must be sorted")

    if not isinstance(kind, str) or kind.strip() == "":
        errors.append("kind must be a nonempty string")
    elif kind == "structure":
        _validate_structure(data, missing, errors)
    elif kind == "study":
        _validate_study(data, missing, errors)
    elif kind == "interaction":
        _validate_interaction(data, missing, errors)
    elif kind == "candidate_feedback":
        _validate_candidate_feedback(data, missing, errors)
    elif kind == "cohort":
        _validate_cohort(data, missing, errors)
    elif kind == "field_patch":
        _validate_field_patch(data, missing, errors)
    elif kind == "longitudinal_rule_set":
        _validate_longitudinal_rule_set(data, missing, errors)
    else:
        errors.append("unknown kind")

    if missing or errors:
        status = "blocked"
    else:
        status = "ready"

    return {"status": status, "missing": missing, "errors": errors}
