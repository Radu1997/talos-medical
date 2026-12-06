import hashlib
import json


def annotation_request(variant, model_version):
    body = {"variant": variant, "model_version": model_version}
    serialized = json.dumps(body, sort_keys=True, separators=(",", ":"))
    cache_key = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    payload = {"variant": variant, "model_version": model_version}
    return {"cache_key": cache_key, "payload": payload}
