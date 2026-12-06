def plan_sequence_coverage(rows):
    if not isinstance(rows, list):
        raise ValueError("rows must be a list")
    seen_ids = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each row must be a dict")
        rid = row.get("id")
        if not isinstance(rid, str) or rid == "":
            raise ValueError("each row must have a nonempty string id")
        if rid in seen_ids:
            raise ValueError("row ids must be distinct")
        seen_ids.append(rid)

    valid_kinds = [
        "variant_annotation",
        "transcript_annotation",
        "protein_sequence",
        "uniprot_reference",
    ]
    flag_names = [
        "sequence_verified",
        "canonical",
        "residue_verified",
        "alleles_verified",
        "protein_identity_verified",
    ]

    unresolved = []
    cache_work = []
    cache_index = {}
    supported = []
    supported_index = {}

    for row in rows:
        rid = row.get("id")
        reason = row.get("reason")
        has_reason = isinstance(reason, str) and reason != ""

        candidate = row.get("candidate")
        is_supported = False
        candidate_key = None
        if not has_reason and isinstance(candidate, dict):
            ckey = candidate.get("key")
            if isinstance(ckey, str) and ckey != "":
                all_flags = True
                for flag in flag_names:
                    if candidate.get(flag) is not True:
                        all_flags = False
                if all_flags:
                    is_supported = True
                    candidate_key = ckey

        if is_supported:
            if candidate_key in supported_index:
                entry = supported[supported_index[candidate_key]]
                entry["row_ids"].append(rid)
            else:
                supported_index[candidate_key] = len(supported)
                supported.append(
                    {
                        "key": candidate_key,
                        "row_ids": [rid],
                        "scope": "single_variant_canonical_background",
                        "phase": "unknown",
                    }
                )
        else:
            if has_reason:
                out_reason = reason
            else:
                out_reason = "insufficient_verified_evidence"

            if out_reason == "cache_missing":
                requests = row.get("cache_requests")
                has_valid = False
                if isinstance(requests, list):
                    for req in requests:
                        if isinstance(req, dict):
                            rkey = req.get("key")
                            rkind = req.get("kind")
                            if (
                                isinstance(rkey, str)
                                and rkey != ""
                                and isinstance(rkind, str)
                                and rkind in valid_kinds
                            ):
                                has_valid = True
                if has_valid:
                    action = "cache_required"
                else:
                    action = "capture_cache_identity"
            elif out_reason == "invalid_snv":
                action = "input_review"
            elif out_reason == "no_exact_sequence_match":
                action = "sequence_identity_review"
            else:
                action = "evidence_review"

            unresolved.append({"id": rid, "reason": out_reason, "action": action})

        requests = row.get("cache_requests")
        if isinstance(requests, list):
            for req in requests:
                if isinstance(req, dict):
                    rkey = req.get("key")
                    rkind = req.get("kind")
                    if (
                        isinstance(rkey, str)
                        and rkey != ""
                        and isinstance(rkind, str)
                        and rkind in valid_kinds
                    ):
                        dedup_key = rkey + "\u0000" + rkind
                        if dedup_key in cache_index:
                            cache_work[cache_index[dedup_key]]["row_ids"].append(rid)
                        else:
                            cache_index[dedup_key] = len(cache_work)
                            cache_work.append(
                                {"key": rkey, "kind": rkind, "row_ids": [rid]}
                            )

    return {
        "unresolved": unresolved,
        "cache_work": cache_work,
        "supported_candidates": supported,
        "folds_submitted": 0,
        "external_requests": 0,
        "interpretation": "canonical-background",
        "limitations": "unknown phase",
    }
