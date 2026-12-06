import hashlib
import json


def field_patch_digest(field_patch):
    return hashlib.sha256(
        json.dumps(field_patch, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
