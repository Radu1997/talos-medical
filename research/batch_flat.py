def batch_flat(batches):
    result = []
    for b in batches:
        result.extend(b)
    return result
