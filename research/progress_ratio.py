def progress_ratio(progress, regress):
    total = progress + regress
    if total > 0:
        return progress / total
    return 0.0
