def _is_nonempty_string(value):
    return isinstance(value, str) and value.strip() != ""


def _is_nonempty_string_list(value):
    if not isinstance(value, list) or len(value) == 0:
        return False
    for item in value:
        if not _is_nonempty_string(item):
            return False
    return True


def _record_qualifies(record):
    if not isinstance(record, dict):
        return False
    if record.get("review_status") != "approved":
        return False
    if record.get("normalized") is not True:
        return False
    if record.get("assembly") not in ("GRCh37", "GRCh38"):
        return False
    string_fields = (
        "variant_key",
        "reviewer",
        "review_id",
        "normalization_version",
        "alphagenome_model",
        "boltz_model",
        "source_ref",
    )
    for field in string_fields:
        if not _is_nonempty_string(record.get(field)):
            return False
    list_fields = ("evidence_refs", "reviewed_rule_ids", "ontology_terms")
    for field in list_fields:
        if not _is_nonempty_string_list(record.get(field)):
            return False
    return True


def _dicts_equal(left, right):
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    if len(left) != len(right):
        return False
    for key in left.keys():
        if key not in right:
            return False
        if left.get(key) != right.get(key):
            return False
    return True


def _build_approved(record):
    approved = {}
    allowed_fields = (
        "id",
        "review_status",
        "normalized",
        "assembly",
        "variant_key",
        "reviewer",
        "review_id",
        "normalization_version",
        "alphagenome_model",
        "boltz_model",
        "source_ref",
        "evidence_refs",
        "reviewed_rule_ids",
        "ontology_terms",
    )
    for field in allowed_fields:
        if field in record:
            value = record.get(field)
            if isinstance(value, list):
                approved[field] = list(value)
            else:
                approved[field] = value
    approved["reviewed"] = True
    approved["phase"] = "unknown"
    approved["fold_ready"] = False
    return approved


def validate_registry(records):
    if not isinstance(records, list):
        raise ValueError("records must be a list")
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("each record must be a dict")
        record_id = record.get("id")
        if not _is_nonempty_string(record_id):
            raise ValueError("each record must have a nonempty string id")

    grouped = {}
    order = []
    for record in records:
        record_id = record.get("id")
        if record_id not in grouped:
            grouped[record_id] = []
            order.append(record_id)
        grouped[record_id].append(record)

    approved = []
    unresolved = []
    status_changes = []

    for record_id in order:
        group = grouped.get(record_id)
        first = group[0]
        conflict = False
        for other in group:
            if not _dicts_equal(first, other):
                conflict = True
                break
        if conflict:
            for _ in group:
                unresolved.append({"id": record_id, "reason": "conflicting_immutable_record"})
            continue
        record = first
        if _record_qualifies(record):
            approved.append(_build_approved(record))
        else:
            unresolved.append({"id": record_id, "reason": "approval_or_evidence_missing"})

    return {"approved": approved, "unresolved": unresolved, "status_changes": status_changes}
