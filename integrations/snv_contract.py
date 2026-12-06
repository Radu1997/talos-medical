"""Normalize supported single-nucleotide variants with explicit assembly and coordinate conventions."""
import re

_CANONICAL = {'1','2','3','4','5','6','7','8','9','10','11','12','13','14','15','16','17','18','19','20','21','22','X','Y'}
_ALLELE_RE = re.compile(r'^[ACGT]$')
_CIGAR_OK = {'', '1M', '1X'}

def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)

def _canonical_chrom(text):
    if not isinstance(text, str):
        raise ValueError('chromosome text must be a string')
    s = text.strip()
    if s.lower().startswith('chr'):
        s = s[3:]
    s = s.upper()
    if s not in _CANONICAL:
        raise ValueError('unsupported chromosome')
    return s

def _assembly(build):
    if not isinstance(build, str):
        raise ValueError('genomeBuild must be a string')
    b = build.strip()
    if b in ('GRCh37', 'GRCh37/hg19'):
        return 'GRCh37', 'grch37.rest.ensembl.org'
    if b in ('GRCh38', 'GRCh38/hg38'):
        return 'GRCh38', 'rest.ensembl.org'
    raise ValueError('unsupported genomeBuild')

def normalize_snv(resource):
    if not isinstance(resource, dict):
        raise ValueError('resource must be a dict')

    refseq = resource.get('referenceSeq')
    if not isinstance(refseq, dict):
        raise ValueError('referenceSeq must be a dict')

    variants = resource.get('variant')
    if not isinstance(variants, list) or len(variants) != 1:
        raise ValueError('variant must be a list of exactly one dict')
    variant = variants[0]
    if not isinstance(variant, dict):
        raise ValueError('variant entry must be a dict')

    assembly, host = _assembly(refseq.get('genomeBuild'))

    chrom_obj = refseq.get('chromosome')
    if not isinstance(chrom_obj, dict):
        raise ValueError('referenceSeq.chromosome must be a dict')
    chromosome = _canonical_chrom(chrom_obj.get('text'))

    cs = resource.get('coordinateSystem')
    if not _is_int(cs) or cs not in (0, 1):
        raise ValueError('coordinateSystem must be int 0 or 1')

    start = variant.get('start')
    if not _is_int(start):
        raise ValueError('start must be an int')
    if cs == 0 and start < 0:
        raise ValueError('start must be >= 0 for coordinateSystem 0')
    if cs == 1 and start < 1:
        raise ValueError('start must be >= 1 for coordinateSystem 1')

    ref = variant.get('referenceAllele')
    alt = variant.get('observedAllele')
    if not isinstance(ref, str) or not _ALLELE_RE.fullmatch(ref):
        raise ValueError('referenceAllele must be one uppercase ACGT')
    if not isinstance(alt, str) or not _ALLELE_RE.fullmatch(alt):
        raise ValueError('observedAllele must be one uppercase ACGT')
    if ref == alt:
        raise ValueError('ref and alt must differ')

    cigar = variant.get('cigar')
    if cigar is not None:
        if not isinstance(cigar, str):
            raise ValueError('cigar must be a string')
        if cigar not in _CIGAR_OK:
            raise ValueError('variant cigar requires normalization')

    end = variant.get('end')
    end_inferred = False
    if end is not None:
        if not _is_int(end):
            raise ValueError('end must be an int')
        if cs == 0:
            if end != start + 1:
                raise ValueError('end must equal start+1 for coordinateSystem 0')
        else:
            if end != start:
                raise ValueError('end must equal start for coordinateSystem 1')
    else:
        end_inferred = True

    if cs == 0:
        position = start + 1
    else:
        position = start

    return {
        'assembly': assembly,
        'host': host,
        'chromosome': chromosome,
        'position': position,
        'ref': ref,
        'alt': alt,
        'end_inferred': end_inferred,
    }
