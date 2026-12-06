def batch_count(keys, size):
    if size > 0:
        return (len(keys) + size - 1) // size
    return 0
