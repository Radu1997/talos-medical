def regulatory_gate(sequence_mapping_done, regulatory_done):
    if not sequence_mapping_done:
        return "blocked"
    if regulatory_done:
        return "complete"
    return "ready"
