def fold_terminal(status):
    return status in ("completed", "failed", "unavailable")
