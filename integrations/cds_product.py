"""Translate coding-sequence input into a protein product record."""
import re

_CODON_TABLE = {
    'TTT': 'F', 'TTC': 'F', 'TTA': 'L', 'TTG': 'L',
    'CTT': 'L', 'CTC': 'L', 'CTA': 'L', 'CTG': 'L',
    'ATT': 'I', 'ATC': 'I', 'ATA': 'I', 'ATG': 'M',
    'GTT': 'V', 'GTC': 'V', 'GTA': 'V', 'GTG': 'V',
    'TCT': 'S', 'TCC': 'S', 'TCA': 'S', 'TCG': 'S',
    'CCT': 'P', 'CCC': 'P', 'CCA': 'P', 'CCG': 'P',
    'ACT': 'T', 'ACC': 'T', 'ACA': 'T', 'ACG': 'T',
    'GCT': 'A', 'GCC': 'A', 'GCA': 'A', 'GCG': 'A',
    'TAT': 'Y', 'TAC': 'Y', 'TAA': '*', 'TAG': '*',
    'CAT': 'H', 'CAC': 'H', 'CAA': 'Q', 'CAG': 'Q',
    'AAT': 'N', 'AAC': 'N', 'AAA': 'K', 'AAG': 'K',
    'GAT': 'D', 'GAC': 'D', 'GAA': 'E', 'GAG': 'E',
    'TGT': 'C', 'TGC': 'C', 'TGA': '*', 'TGG': 'W',
    'CGT': 'R', 'CGC': 'R', 'CGA': 'R', 'CGG': 'R',
    'AGT': 'S', 'AGC': 'S', 'AGA': 'R', 'AGG': 'R',
    'GGT': 'G', 'GGC': 'G', 'GGA': 'G', 'GGG': 'G',
}

_STOP_CODONS = frozenset(('TAA', 'TAG', 'TGA'))
_DNA_RE = re.compile(r'^[ACGT]+$')
_ID_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*\.[1-9][0-9]*$')


def _validate_id(value, name):
    if not isinstance(value, str):
        raise TypeError('%s must be a string' % name)
    if not value:
        raise ValueError('%s must be nonempty' % name)
    if not _ID_RE.fullmatch(value):
        raise ValueError('%s must be a versioned accession ending in .<positive digits>' % name)
    return value


def _translate(cds):
    peptide = []
    for i in range(0, len(cds), 3):
        codon = cds[i:i + 3]
        aa = _CODON_TABLE.get(codon)
        if aa is None:
            raise ValueError('invalid codon %r' % codon)
        peptide.append(aa)
    return ''.join(peptide)


def _validate_cds_structure(cds):
    if not isinstance(cds, str):
        raise TypeError('cds must be a string')
    if not cds:
        raise ValueError('cds must be nonempty')
    if not _DNA_RE.fullmatch(cds):
        raise ValueError('cds must be uppercase unambiguous DNA (A/C/G/T)')
    if len(cds) % 3 != 0:
        raise ValueError('cds length must be divisible by 3')
    if len(cds) < 6:
        raise ValueError('cds must contain at least a start and stop codon')
    if cds[:3] != 'ATG':
        raise ValueError('cds must begin with ATG')
    terminal = cds[-3:]
    if terminal not in _STOP_CODONS:
        raise ValueError('cds must end with a terminal stop codon')
    for i in range(3, len(cds) - 3, 3):
        if cds[i:i + 3] in _STOP_CODONS:
            raise ValueError('cds contains an internal stop codon')


def _validate_edit(edit, cds):
    if not isinstance(edit, (tuple, list)):
        raise TypeError('edit must be a tuple or list')
    if len(edit) != 3:
        raise ValueError('edit must have exactly 3 elements')
    offset0, ref, alt = edit
    if isinstance(offset0, bool) or not isinstance(offset0, int):
        raise TypeError('edit offset0 must be an integer (not bool)')
    if offset0 < 0:
        raise ValueError('edit offset0 must be >= 0')
    for name, val in (('expected_coding_ref', ref), ('coding_alt', alt)):
        if not isinstance(val, str):
            raise TypeError('%s must be a string' % name)
        if not val:
            raise ValueError('%s must be nonempty' % name)
        if not _DNA_RE.fullmatch(val):
            raise ValueError('%s must be uppercase unambiguous DNA' % name)
    if len(ref) != len(alt):
        raise ValueError('edit alleles must be equal length (substitutions only)')
    if ref == alt:
        raise ValueError('edit alleles must differ')
    if offset0 + len(ref) > len(cds):
        raise ValueError('edit extends beyond cds')
    if cds[offset0:offset0 + len(ref)] != ref:
        raise ValueError('edit expected_coding_ref does not match cds at offset0')
    return offset0, ref, alt


def translate_cds_product(cds, reference_protein, transcript_id, protein_id, edit=None):
    _validate_id(transcript_id, 'transcript_id')
    _validate_id(protein_id, 'protein_id')
    if not isinstance(reference_protein, str):
        raise TypeError('reference_protein must be a string')
    _validate_cds_structure(cds)

    ref_peptide = _translate(cds)
    if ref_peptide[-1] != '*':
        raise ValueError('cds must end with a terminal stop codon')
    ref_peptide = ref_peptide[:-1]
    if ref_peptide != reference_protein:
        raise ValueError('reference_protein does not match cds translation')

    if edit is None:
        return ref_peptide

    offset0, ref, alt = _validate_edit(edit, cds)

    edited = cds[:offset0] + alt + cds[offset0 + len(ref):]

    if edited[:3] != 'ATG':
        raise ValueError('edit destroys the start codon')
    if edited[-3:] not in _STOP_CODONS:
        raise ValueError('edit destroys the terminal stop codon')
    for i in range(3, len(edited) - 3, 3):
        if edited[i:i + 3] in _STOP_CODONS:
            raise ValueError('edit introduces a premature stop codon')

    edited_peptide = _translate(edited)
    if edited_peptide[-1] != '*':
        raise ValueError('edited cds lacks terminal stop')
    return edited_peptide[:-1]
