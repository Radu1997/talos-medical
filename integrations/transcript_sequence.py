def validate_transcript_sequence(payload, transcript_id, transcript_version):
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")
    if not isinstance(transcript_id, str):
        raise ValueError("transcript_id must be a string")
    if transcript_id == "":
        raise ValueError("transcript_id must be nonempty")
    if transcript_id != transcript_id.strip():
        raise ValueError("transcript_id must not have surrounding whitespace")
    if "." in transcript_id:
        raise ValueError("transcript_id must be unversioned")
    if transcript_version is not None:
        if isinstance(transcript_version, bool):
            raise ValueError("transcript_version must not be bool")
        if not isinstance(transcript_version, int):
            raise ValueError("transcript_version must be a positive integer or None")
        if transcript_version <= 0:
            raise ValueError("transcript_version must be positive")
    response_id = payload.get("id")
    if not isinstance(response_id, str):
        raise ValueError("payload id must be a string")
    prefix = transcript_id + "."
    if not response_id.startswith(prefix):
        raise ValueError("payload id base does not match transcript_id")
    version_text = response_id[len(prefix):]
    if version_text == "":
        raise ValueError("payload id missing version")
    for ch in version_text:
        if ch < "0" or ch > "9":
            raise ValueError("payload id version must be decimal digits")
    if version_text[0] == "0":
        raise ValueError("payload id version must be positive without leading zeros")
    response_version = int(version_text)
    if response_version <= 0:
        raise ValueError("payload id version must be positive")
    if transcript_version is not None:
        if response_version != transcript_version:
            raise ValueError("payload id version does not match transcript_version")
        version_status = "verified"
        selected_version = response_version
    else:
        version_status = "unverified"
        selected_version = None
    seq = payload.get("seq")
    if not isinstance(seq, str):
        raise ValueError("payload seq must be a string")
    if seq == "":
        raise ValueError("payload seq must be nonempty")
    for ch in seq:
        if ch not in ("A", "C", "G", "T"):
            raise ValueError("payload seq must contain only uppercase ACGT")
    if len(seq) % 3 != 0:
        raise ValueError("payload seq length must be divisible by 3")
    return {
        "cds": seq,
        "response_id": response_id,
        "version_status": version_status,
        "transcript_version": selected_version,
    }
