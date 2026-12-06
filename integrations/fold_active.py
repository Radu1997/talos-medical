def fold_active(status):
    return status in ("queued", "mapping_ready", "folding")
