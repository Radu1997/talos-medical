import hashlib
import json


def cohort_manifest(lineages, population):
    payload = {"lineages": lineages, "population": population}
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    return {"population": population, "count": len(lineages), "digest": digest}
