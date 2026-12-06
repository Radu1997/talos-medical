from copy import deepcopy


def resolve_guideline_options(context, guidelines):
    if not isinstance(context, dict):
        raise ValueError("context must be a dict")
    if "cancer_type" not in context or "stage" not in context or "prior_lines" not in context:
        raise ValueError("context missing required keys")
    cancer_type = context["cancer_type"]
    stage = context["stage"]
    prior_lines = context["prior_lines"]
    if not isinstance(cancer_type, str) or not cancer_type.strip():
        raise ValueError("cancer_type must be nonempty string")
    if not isinstance(stage, str) or not stage.strip():
        raise ValueError("stage must be nonempty string")
    if not isinstance(prior_lines, list):
        raise ValueError("prior_lines must be a list")
    seen = []
    for item in prior_lines:
        if not isinstance(item, str) or not item.strip():
            raise ValueError("prior_lines entries must be nonempty strings")
        if item in seen:
            raise ValueError("prior_lines entries must be unique")
        seen.append(item)
    if not isinstance(guidelines, list):
        raise ValueError("guidelines must be a list")
    target_line = len(prior_lines) + 1
    ids = []
    matches = []
    for row in guidelines:
        if not isinstance(row, dict):
            raise ValueError("guideline row must be a dict")
        for key in ("id", "cancer_type", "stage", "regimen", "source", "line", "reviewed"):
            if key not in row:
                raise ValueError("guideline row missing key")
        rid = row["id"]
        if not isinstance(rid, str) or not rid.strip():
            raise ValueError("id must be nonempty string")
        if rid in ids:
            raise ValueError("duplicate guideline id")
        ids.append(rid)
        for key in ("cancer_type", "stage", "regimen", "source"):
            if not isinstance(row[key], str) or not row[key].strip():
                raise ValueError("guideline string fields must be nonempty")
        line = row["line"]
        if isinstance(line, bool) or not isinstance(line, int) or line <= 0:
            raise ValueError("line must be positive integer")
        if row["reviewed"] is not True:
            raise ValueError("reviewed must be exactly True")
        if row["cancer_type"] == cancer_type and row["stage"] == stage and line == target_line:
            matches.append(row)
    ordered = []
    remaining = []
    for row in matches:
        remaining.append(row)
    while remaining:
        best_index = 0
        best = remaining[0]
        i = 1
        while i < len(remaining):
            cand = remaining[i]
            if cand["line"] < best["line"] or (cand["line"] == best["line"] and cand["id"] < best["id"]):
                best = cand
                best_index = i
            i += 1
        ordered.append(deepcopy(best))
        new_remaining = []
        j = 0
        while j < len(remaining):
            if j != best_index:
                new_remaining.append(remaining[j])
            j += 1
        remaining = new_remaining
    if ordered:
        status = "options_available"
        unresolved = []
    else:
        status = "unresolved"
        unresolved = [{"reason": "no_matching_reviewed_guideline"}]
    return {
        "status": status,
        "options": ordered,
        "unresolved": unresolved,
        "guideline_claim": "limited_to_supplied_reviewed_rules",
        "clinical_recommendation": False,
    }
