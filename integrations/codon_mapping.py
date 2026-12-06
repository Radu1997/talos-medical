"""Reference CDS-to-genome mapping from Ensembl; positions are one-based."""


def map_codons(cds, translated_rows, mappings, assembly):
    if not mappings or not cds:
        raise ValueError('CDS and genomic mapping required')
    strands = {m.get('strand') for m in mappings}
    chroms = {m.get('seq_region_name') for m in mappings}
    if len(strands) != 1 or len(chroms) != 1:
        raise ValueError('Ambiguous chromosome or strand')
    strand = next(iter(strands))
    chrom = next(iter(chroms))
    if isinstance(strand, bool) or strand not in (-1, 1):
        raise ValueError('Ambiguous chromosome or strand')
    if any(m.get('gap') or m.get('assembly_name') != assembly or m.get('coord_system') != 'chromosome' for m in mappings):
        raise ValueError('Gapped or incompatible assembly mapping')
    segments = sorted(mappings, key=lambda m: m['start'], reverse=strand == -1)
    coords = []
    for m in segments:
        start, end = m['start'], m['end']
        if isinstance(start, bool) or isinstance(end, bool):
            raise ValueError('Invalid interval')
        if not isinstance(start, int) or not isinstance(end, int) or start < 1 or start > end:
            raise ValueError('Invalid interval')
        coords.extend(range(start, end + 1) if strand == 1 else range(end, start - 1, -1))
    if len(coords) != len(cds) or len(set(coords)) != len(coords):
        raise ValueError('CDS and mapped intervals differ in length or overlap')
    seen_offsets = set()
    seen_residues = set()
    result = []
    for row in translated_rows:
        offset = row['transcript_offset_0_based']
        residue = row['residue']
        if isinstance(offset, bool) or not isinstance(offset, int):
            raise ValueError('Invalid transcript offset')
        if offset < 0 or offset % 3 != 0 or offset + 3 > len(cds):
            raise ValueError('Invalid transcript offset')
        if isinstance(residue, bool) or not isinstance(residue, int):
            raise ValueError('Invalid residue')
        if residue < 1 or residue != offset // 3 + 1:
            raise ValueError('Residue does not match transcript offset')
        if offset in seen_offsets or residue in seen_residues:
            raise ValueError('Duplicate offset or residue')
        seen_offsets.add(offset)
        seen_residues.add(residue)
        if cds[offset:offset + 3] != row['codon'] or len(coords[offset:offset + 3]) != 3:
            raise ValueError('Codon alignment mismatch')
        result.append({**row, 'chromosome': chrom, 'genomic_positions_1_based': coords[offset:offset + 3], 'strand': strand, 'assembly': assembly})
    return result
