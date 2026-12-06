def cohort_complete(pack):
    count = pack.get("count", 0)
    manifest = pack.get("manifest", {})
    digest = manifest.get("digest")
    return count > 0 and isinstance(digest, str) and digest != ""
