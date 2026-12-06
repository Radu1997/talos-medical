def exon_skip_protein(protein, start, end):
    return protein[:start - 1] + protein[end:]
