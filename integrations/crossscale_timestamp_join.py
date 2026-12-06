"""Pure deterministic cross-scale timestamp join (v3)."""


def _is_valid_identity(obj):
    if not isinstance(obj, dict):
        return False
    for key in ("subject_id", "specimen_id", "version"):
        value = obj.get(key)
        if not isinstance(value, str):
            return False
        if value.strip() == "":
            return False
    index = obj.get("timestamp_index")
    if isinstance(index, bool):
        return False
    if not isinstance(index, int):
        return False
    if index < 0:
        return False
    return True


def _identity_key(obj):
    return (
        obj.get("subject_id"),
        obj.get("specimen_id"),
        obj.get("version"),
        obj.get("timestamp_index"),
    )


def _endpoint_valid(endpoint):
    return _is_valid_identity(endpoint)


def crossscale_timestamp_join_v3(payload: dict) -> dict:
    """Pure deterministic join; returns {'accepted': [...], 'rejected': [...]}."""
    if not isinstance(payload, dict):
        raise TypeError("payload must be a dict")

    links = payload.get("links")
    states = payload.get("states")
    if links is None:
        links = []
    if states is None:
        states = []
    if not isinstance(links, list):
        raise TypeError("links must be a list")
    if not isinstance(states, list):
        raise TypeError("states must be a list")

    # Validate all state identities first.
    states_valid = True
    for state in states:
        if not _is_valid_identity(state):
            states_valid = False
            break

    # Validate all link endpoints.
    link_validity = []
    for link in links:
        if not isinstance(link, dict):
            link_validity.append(False)
            continue
        from_ep = link.get("from")
        to_ep = link.get("to")
        if not _endpoint_valid(from_ep) or not _endpoint_valid(to_ep):
            link_validity.append(False)
        else:
            link_validity.append(True)

    accepted = []
    rejected = []

    if not states_valid:
        for i in range(len(links)):
            rejected.append({"link_index": i, "reason": "invalid_identity"})
        return {"accepted": accepted, "rejected": rejected}

    # Index states by complete identity, retaining duplicates.
    index = {}
    for state in states:
        key = _identity_key(state)
        bucket = index.get(key)
        if bucket is None:
            bucket = []
            index[key] = bucket
        bucket.append(state)

    for i in range(len(links)):
        if not link_validity[i]:
            rejected.append({"link_index": i, "reason": "invalid_identity"})
            continue

        link = links[i]
        from_ep = link.get("from")
        to_ep = link.get("to")

        from_bucket = index.get(_identity_key(from_ep))
        to_bucket = index.get(_identity_key(to_ep))

        from_count = 0 if from_bucket is None else len(from_bucket)
        to_count = 0 if to_bucket is None else len(to_bucket)

        from_reason = None
        if from_count == 0:
            from_reason = "unresolved_endpoint"
        elif from_count > 1:
            from_reason = "ambiguous_endpoint"

        to_reason = None
        if to_count == 0:
            to_reason = "unresolved_endpoint"
        elif to_count > 1:
            to_reason = "ambiguous_endpoint"

        if from_reason is not None:
            rejected.append({"link_index": i, "reason": from_reason})
            continue
        if to_reason is not None:
            rejected.append({"link_index": i, "reason": to_reason})
            continue

        from_state = from_bucket[0]
        to_state = to_bucket[0]

        if from_state.get("subject_id") != to_state.get("subject_id"):
            rejected.append({"link_index": i, "reason": "cross_subject"})
            continue
        if from_state.get("specimen_id") != to_state.get("specimen_id"):
            rejected.append({"link_index": i, "reason": "cross_specimen"})
            continue

        accepted.append({
            "link_index": i,
            "from_state": dict(from_state),
            "to_state": dict(to_state),
        })

    return {"accepted": accepted, "rejected": rejected}
