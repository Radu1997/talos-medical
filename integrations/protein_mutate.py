def protein_mutate(protein, residue_index_1based, alt_aa):
    index = residue_index_1based - 1
    return protein[:index] + alt_aa + protein[index + 1:]
