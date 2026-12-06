def fold_pending(status):
    return status in ("mapping_ready", "folding")
