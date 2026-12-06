def validate_ensembl_release(payload, expected_release):
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")
    if "releases" not in payload:
        raise ValueError("payload missing releases")
    releases = payload["releases"]
    if not isinstance(releases, list):
        raise ValueError("releases must be a list")
    if len(releases) != 1:
        raise ValueError("releases must contain exactly one entry")
    observed = releases[0]
    if isinstance(observed, bool) or not isinstance(observed, int):
        raise ValueError("release must be a positive integer")
    if observed <= 0:
        raise ValueError("release must be a positive integer")
    if expected_release is not None:
        if isinstance(expected_release, bool) or not isinstance(expected_release, int):
            raise ValueError("expected_release must be None or a positive integer")
        if expected_release <= 0:
            raise ValueError("expected_release must be None or a positive integer")
    if expected_release is None:
        return {"release": observed, "release_status": "observed_unpinned"}
    if observed != expected_release:
        raise ValueError("observed release does not match expected release")
    return {"release": observed, "release_status": "verified_expected"}
