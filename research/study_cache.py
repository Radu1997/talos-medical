import hashlib
import json

def study_cache_key(cohort_digest, biomarkers, estimand):
    payload = {"cohort_digest": cohort_digest, "biomarkers": biomarkers, "estimand": estimand}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
