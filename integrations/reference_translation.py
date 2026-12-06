_AA = "ACDEFGHIKLMNPQRSTVWY"
_ASCII_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_DIGITS = "0123456789"
_ID_CHARS = _ASCII_LETTERS + _DIGITS + "_"
_VER_FIRST = "123456789"


def _is_positive_int(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, int):
        return False
    return value > 0


def _is_valid_aa_seq(value):
    if not isinstance(value, str):
        return False
    if len(value) == 0:
        return False
    for ch in value:
        if ch not in _AA:
            return False
    return True


def _is_valid_translation_id(value):
    if not isinstance(value, str):
        return False
    if len(value) == 0:
        return False
    for ch in value:
        if ch not in _ID_CHARS:
            return False
    return True


def _is_valid_version_suffix(value):
    if not isinstance(value, str):
        return False
    if len(value) == 0:
        return False
    if value[0] not in _VER_FIRST:
        return False
    for ch in value:
        if ch not in _DIGITS:
            return False
    return True


def validate_reference_translation(payload, translation_id, translation_version, conceptual_protein):
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    if not isinstance(translation_id, str):
        raise ValueError("translation_id must be a string")
    if len(translation_id) == 0:
        raise ValueError("translation_id must be nonempty")
    if translation_id != translation_id.strip():
        raise ValueError("translation_id must not have surrounding whitespace")
    if "." in translation_id:
        raise ValueError("translation_id must be unversioned")
    if not _is_valid_translation_id(translation_id):
        raise ValueError("translation_id has invalid characters")

    if translation_version is not None:
        if not _is_positive_int(translation_version):
            raise ValueError("translation_version must be None or a positive integer")

    if not _is_valid_aa_seq(conceptual_protein):
        raise ValueError("conceptual_protein must be a nonempty uppercase standard amino-acid sequence")

    if "id" not in payload:
        raise ValueError("payload missing id")
    response_id = payload.get("id")
    if not isinstance(response_id, str):
        raise ValueError("payload id must be a string")

    prefix = translation_id + "."
    if not response_id.startswith(prefix):
        raise ValueError("payload id does not match translation identity")
    version_part = response_id[len(prefix):]
    if not _is_valid_version_suffix(version_part):
        raise ValueError("payload id version malformed")
    response_version = int(version_part)

    if "seq" not in payload:
        raise ValueError("payload missing seq")
    response_seq = payload.get("seq")
    if not _is_valid_aa_seq(response_seq):
        raise ValueError("payload seq must be a nonempty uppercase standard amino-acid sequence")
    if response_seq != conceptual_protein:
        raise ValueError("payload seq does not match conceptual protein")

    if translation_version is not None:
        if response_version != translation_version:
            raise ValueError("payload version does not match translation_version")
        version_status = "verified"
        out_version = translation_version
    else:
        version_status = "unverified"
        out_version = None

    return {
        "protein_sequence": response_seq,
        "response_id": response_id,
        "translation_version": out_version,
        "version_status": version_status,
        "sequence_status": "exact_cds_match",
    }
