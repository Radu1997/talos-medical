import hashlib
import json


def build_study_queries(cohort_digest, biomarkers, top_k):
    digests = []
    for name in sorted(biomarkers):
        payload = json.dumps(
            {"cohort_digest": cohort_digest, "biomarker": name},
            sort_keys=True,
            separators=(",", ":")
        )
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        digests.append(digest)
    return digests[:top_k]
