def query_batch(keys, size):
    return [keys[i:i+size] for i in range(0, len(keys), size)]
