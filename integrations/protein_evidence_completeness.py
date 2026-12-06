def _is_positive_int(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, int):
        return False
    return value > 0


def _is_exactly_true(value):
    return value is True


def _validate_rows(rows):
    if not isinstance(rows, list):
        raise ValueError("rows must be a list")
    seen = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each row must be a dict")
        if "id" not in row:
            raise ValueError("row missing id")
        rid = row.get("id")
        if not isinstance(rid, str):
            raise ValueError("id must be a string")
        if rid == "":
            raise ValueError("id must be nonempty")
        if rid in seen:
            raise ValueError("duplicate id")
        seen.append(rid)
    return seen


def _version_fields_valid(row):
    expected_protein = row.get("expected_protein_version")
    observed_protein = row.get("observed_protein_version")
    expected_transcript = row.get("expected_transcript_version")
    observed_transcript = row.get("observed_transcript_version")
    if not _is_positive_int(expected_protein):
        return False
    if not _is_positive_int(observed_protein):
        return False
    if not _is_positive_int(expected_transcript):
        return False
    if not _is_positive_int(observed_transcript):
        return False
    return True


def _versions_match(row):
    if not _version_fields_valid(row):
        return False
    if row.get("expected_protein_version") != row.get("observed_protein_version"):
        return False
    if row.get("expected_transcript_version") != row.get("observed_transcript_version"):
        return False
    return True


def _classify_row(row):
    missing = []
    version_link = row.get("version_link")
    protein_equal = row.get("protein_equal")
    release_verified = row.get("release_verified")
    cds_translation_verified = row.get("cds_translation_verified")

    if not _is_exactly_true(version_link):
        missing.append("version_link")
    if not _is_exactly_true(protein_equal):
        missing.append("protein_equal")
    if not _is_exactly_true(release_verified):
        missing.append("release_verified")
    if not _is_exactly_true(cds_translation_verified):
        missing.append("cds_translation_verified")

    if not _version_fields_valid(row):
        missing.append("version_provenance_missing")
    else:
        if not _versions_match(row):
            missing.append("version_mismatch")

    if len(missing) == 0:
        status = "evidence_complete"
    else:
        status = "unresolved"

    record = {
        "id": row.get("id"),
        "status": status,
        "missing": missing,
        "fold_ready": False,
        "phase": "unknown",
    }
    return record


def _is_version_linked(row):
    if not _is_exactly_true(row.get("version_link")):
        return False
    if not _version_fields_valid(row):
        return False
    if not _versions_match(row):
        return False
    return True


def classify_evidence(rows):
    _validate_rows(rows)
    records = []
    qualified_count = 0
    unresolved_count = 0
    version_linked_count = 0
    for row in rows:
        record = _classify_row(row)
        records.append(record)
        if record.get("status") == "evidence_complete":
            qualified_count = qualified_count + 1
        else:
            unresolved_count = unresolved_count + 1
        if _is_version_linked(row):
            version_linked_count = version_linked_count + 1
    result = {
        "records": records,
        "qualified_count": qualified_count,
        "unresolved_count": unresolved_count,
        "version_linked_count": version_linked_count,
    }
    return result
