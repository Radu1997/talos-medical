from copy import deepcopy


def validate_vep_response(rows, normalized):
    if not isinstance(rows, list):
        raise ValueError('rows must be a list')
    if len(rows) != 1:
        raise ValueError('rows must contain exactly one element')
    row = rows[0]
    if not isinstance(row, dict):
        raise ValueError('row must be a dict')
    if not isinstance(normalized, dict):
        raise ValueError('normalized must be a dict')

    assembly = normalized.get('assembly')
    if assembly != 'GRCh37' and assembly != 'GRCh38':
        raise ValueError('normalized assembly must be GRCh37 or GRCh38')

    chromosome = normalized.get('chromosome')
    if not isinstance(chromosome, str):
        raise ValueError('normalized chromosome must be a string')
    canonical_chromosomes = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', '12', '13', '14', '15', '16', '17', '18', '19', '20', '21', '22', 'X', 'Y']
    if chromosome not in canonical_chromosomes:
        raise ValueError('normalized chromosome is not canonical')

    position = normalized.get('position')
    if isinstance(position, bool) or not isinstance(position, int):
        raise ValueError('normalized position must be a positive integer')
    if position <= 0:
        raise ValueError('normalized position must be positive')

    ref = normalized.get('ref')
    alt = normalized.get('alt')
    if not isinstance(ref, str) or not isinstance(alt, str):
        raise ValueError('normalized ref and alt must be strings')
    if len(ref) != 1 or len(alt) != 1:
        raise ValueError('normalized ref and alt must be single letters')
    if ref not in 'ACGT' or alt not in 'ACGT':
        raise ValueError('normalized ref and alt must be uppercase ACGT')
    if ref == alt:
        raise ValueError('normalized ref and alt must be distinct')

    if 'assembly_name' not in row:
        raise ValueError('missing assembly_name')
    if row.get('assembly_name') != assembly:
        raise ValueError('assembly_name does not match normalized assembly')

    if 'seq_region_name' not in row:
        raise ValueError('missing seq_region_name')
    seq_region_name = row.get('seq_region_name')
    if not isinstance(seq_region_name, str):
        raise ValueError('seq_region_name must be a string')
    region = seq_region_name
    if region.startswith('chr'):
        region = region[3:]
    if region != chromosome:
        raise ValueError('seq_region_name does not match normalized chromosome')

    if 'start' not in row:
        raise ValueError('missing start')
    start = row.get('start')
    if isinstance(start, bool) or not isinstance(start, int):
        raise ValueError('start must be a positive integer')
    if start <= 0:
        raise ValueError('start must be positive')
    if start != position:
        raise ValueError('start does not match normalized position')

    if 'end' not in row:
        raise ValueError('missing end')
    end = row.get('end')
    if isinstance(end, bool) or not isinstance(end, int):
        raise ValueError('end must be a positive integer')
    if end <= 0:
        raise ValueError('end must be positive')
    if end != position:
        raise ValueError('end does not match normalized position')

    if 'strand' not in row:
        raise ValueError('missing strand')
    strand = row.get('strand')
    if isinstance(strand, bool) or not isinstance(strand, int):
        raise ValueError('strand must be an integer')
    if strand != 1:
        raise ValueError('strand must be 1')

    if 'allele_string' not in row:
        raise ValueError('missing allele_string')
    allele_string = row.get('allele_string')
    if not isinstance(allele_string, str):
        raise ValueError('allele_string must be a string')
    if allele_string != ref + '/' + alt:
        raise ValueError('allele_string does not match normalized ref/alt')

    return deepcopy(row)
