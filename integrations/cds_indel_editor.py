def _is_int_not_bool(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return False


def _is_upper_acgt(text):
    if not isinstance(text, str):
        return False
    if len(text) == 0:
        return False
    for ch in text:
        if ch != 'A' and ch != 'C' and ch != 'G' and ch != 'T':
            return False
    return True


def _is_upper_acgt_or_empty(text):
    if not isinstance(text, str):
        return False
    for ch in text:
        if ch != 'A' and ch != 'C' and ch != 'G' and ch != 'T':
            return False
    return True


def _is_standard_protein(text):
    if not isinstance(text, str):
        return False
    if len(text) == 0:
        return False
    allowed = 'ACDEFGHIKLMNPQRSTVWY'
    for ch in text:
        found = False
        for a in allowed:
            if ch == a:
                found = True
                break
        if not found:
            return False
    return True


def _codon_index(codon):
    bases = 'TCAG'
    total = 0
    for ch in codon:
        pos = -1
        for i in range(4):
            if bases[i] == ch:
                pos = i
                break
        if pos < 0:
            return -1
        total = total * 4 + pos
    return total


def _translate_cds(cds):
    aa_table = 'FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG'
    protein_chars = []
    i = 0
    n = len(cds)
    while i < n:
        codon = cds[i:i + 3]
        idx = _codon_index(codon)
        if idx < 0:
            return None
        protein_chars.append(aa_table[idx])
        i = i + 3
    return ''.join(protein_chars)


def _has_internal_stop(protein):
    n = len(protein)
    for i in range(n):
        if protein[i] == '*':
            if i != n - 1:
                return True
    return False


def _require_exact_true(container, key):
    if key not in container:
        raise ValueError('missing evidence: ' + key)
    value = container[key]
    if value is not True:
        raise ValueError('evidence must be exactly True: ' + key)
    return True


def _require_exact_false(container, key):
    if key not in container:
        raise ValueError('missing evidence: ' + key)
    value = container[key]
    if value is not False:
        raise ValueError('evidence must be exactly False: ' + key)
    return True


def edit_cds_indel(row):
    if not isinstance(row, dict):
        raise ValueError('row must be a dict')

    required_keys = [
        'cds',
        'reference_protein',
        'assembly',
        'coordinate_convention',
        'orientation',
        'release_verified',
        'transcript_version_verified',
        'protein_version_verified',
        'reference_identity_verified',
        'splice_spanning',
        'overlapping',
        'complex',
        'start',
        'end',
        'ref',
        'alt',
    ]
    for key in required_keys:
        if key not in row:
            raise ValueError('missing field: ' + key)

    cds = row['cds']
    if not _is_upper_acgt(cds):
        raise ValueError('cds must be nonempty uppercase ACGT')
    if len(cds) % 3 != 0:
        raise ValueError('cds length must be divisible by 3')

    reference_protein = row['reference_protein']
    if not _is_standard_protein(reference_protein):
        raise ValueError('reference_protein must be nonempty standard uppercase protein')

    translated = _translate_cds(cds)
    if translated is None:
        raise ValueError('cds translation failed')

    if _has_internal_stop(translated):
        raise ValueError('internal stop codon in reference CDS')

    if translated == reference_protein:
        pass
    else:
        if len(translated) == len(reference_protein) + 1 and translated[len(translated) - 1] == '*':
            prefix = translated[:len(reference_protein)]
            if prefix != reference_protein:
                raise ValueError('reference translation mismatch')
        else:
            raise ValueError('reference translation mismatch')

    assembly = row['assembly']
    if assembly != 'GRCh37' and assembly != 'GRCh38':
        raise ValueError('assembly must be GRCh37 or GRCh38')

    if row['coordinate_convention'] != 'zero_based_half_open':
        raise ValueError('coordinate_convention must be zero_based_half_open')

    if row['orientation'] != 'transcript_coding':
        raise ValueError('orientation must be transcript_coding')

    _require_exact_true(row, 'release_verified')
    _require_exact_true(row, 'transcript_version_verified')
    _require_exact_true(row, 'protein_version_verified')
    _require_exact_true(row, 'reference_identity_verified')

    _require_exact_false(row, 'splice_spanning')
    _require_exact_false(row, 'overlapping')
    _require_exact_false(row, 'complex')

    start = row['start']
    end = row['end']
    if not _is_int_not_bool(start):
        raise ValueError('start must be int excluding bool')
    if not _is_int_not_bool(end):
        raise ValueError('end must be int excluding bool')
    if start < 0 or end < 0:
        raise ValueError('coordinates must be nonnegative')
    if start > end:
        raise ValueError('start must be <= end')
    if end > len(cds):
        raise ValueError('end exceeds cds length')

    ref = row['ref']
    alt = row['alt']
    if not _is_upper_acgt_or_empty(ref):
        raise ValueError('ref must be uppercase ACGT or empty')
    if not _is_upper_acgt_or_empty(alt):
        raise ValueError('alt must be uppercase ACGT or empty')

    ref_nonempty = len(ref) > 0
    alt_nonempty = len(alt) > 0
    if ref_nonempty and alt_nonempty:
        raise ValueError('replacement not supported')
    if not ref_nonempty and not alt_nonempty:
        raise ValueError('noop not supported')

    if cds[start:end] != ref:
        raise ValueError('reference allele mismatch at coordinates')

    if ref_nonempty:
        if end <= start:
            raise ValueError('deletion requires end > start')
    else:
        if start != end:
            raise ValueError('insertion requires start == end')
        if 'boundary_verified' not in row:
            raise ValueError('missing evidence: boundary_verified')
        if row['boundary_verified'] is not True:
            raise ValueError('boundary_verified must be exactly True')

    edited_cds = cds[:start] + alt + cds[end:]
    length_change = len(alt) - len(ref)
    if length_change % 3 == 0:
        classification = 'in_frame'
    else:
        classification = 'frameshift'

    limitations = (
        'canonical single edit only; phase unknown; '
        'no complete mutant protein produced'
    )

    result = {
        'edited_cds': edited_cds,
        'length_change': length_change,
        'classification': classification,
        'fold_ready': False,
        'phase': 'unknown',
        'complete_mutant_protein': False,
        'limitations': limitations,
    }
    return result
