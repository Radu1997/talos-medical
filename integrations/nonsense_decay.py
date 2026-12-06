def nonsense_decay(position, protein_length):
    if position < protein_length - 50:
        return "nmd_candidate"
    return "c_terminal_truncation"
