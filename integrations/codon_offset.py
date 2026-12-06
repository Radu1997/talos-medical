def codon_offset(genomic_pos, exons, cds_start):
    if genomic_pos < cds_start - 1:
        return None
    total = 0
    for start, end in exons:
        if end - 1 < genomic_pos:
            total += max(0, end - max(start, cds_start) + 1)
        elif start - 1 <= genomic_pos <= end - 1:
            total += genomic_pos - (max(start, cds_start) - 1)
            return total
        else:
            return None
    return None