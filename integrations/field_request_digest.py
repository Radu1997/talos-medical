import hashlib
import json


def field_request_digest(patient_id, missing_fields):
    payload = {"patient_id": patient_id, "missing_fields": missing_fields}
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
