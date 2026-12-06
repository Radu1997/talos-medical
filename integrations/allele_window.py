"""Build the reference and alternate windows used for allele-level evidence."""
def build_allele_window(reference, assembly, start0, pos1, ref, alt, width=16384):
    # Validate scalar inputs
    if not isinstance(start0, int) or isinstance(start0, bool):
        raise ValueError("start0 must be an int")
    if not isinstance(pos1, int) or isinstance(pos1, bool):
        raise ValueError("pos1 must be an int")
    if not isinstance(width, int) or isinstance(width, bool):
        raise ValueError("width must be an int")
    if width != 16384:
        raise ValueError("width must be 16384")
    if start0 < 0:
        raise ValueError("start0 must be >= 0")
    if pos1 <= 0:
        raise ValueError("pos1 must be > 0")
    if assembly != "GRCh38":
        raise ValueError("assembly must be a nonempty string")
    if not isinstance(reference, str):
        raise ValueError("reference must be a string")

    def valid_allele(s):
        if not isinstance(s, str) or len(s) == 0:
            return False
        for ch in s:
            if ch not in "ACGT":
                return False
        return True

    if not valid_allele(ref):
        raise ValueError("ref must be a nonempty uppercase ACGT string")
    if not valid_allele(alt):
        raise ValueError("alt must be a nonempty uppercase ACGT string")
    if ref == alt:
        raise ValueError("alt must be distinct from ref")

    if len(ref) > 8192:
        raise ValueError("ref too long for fixed window")
    if len(alt) > 8192:
        raise ValueError("alt too long for fixed window")

    # Reference must be uppercase ACGT (sources are validated too via slicing checks below)
    for ch in reference:
        if ch not in "ACGT":
            raise ValueError("reference must contain only uppercase ACGT")

    half = width // 2  # 8192
    i = pos1 - 1 - start0
    left = i - half

    # Need genuine flanks: 8192 bases before variant and enough after for full window.
    if left < 0:
        raise ValueError("insufficient left flank")
    if i + len(ref) > len(reference):
        raise ValueError("REF extends beyond reference")

    ref_window = reference[left:left + width]
    if len(ref_window) != width:
        raise ValueError("insufficient reference for full window")

    # Build alternate window: left flank + ALT + right flank padded to fixed width.
    right_needed = half - len(alt)
    right_start = i + len(ref)
    right_end = right_start + right_needed
    if right_needed < 0:
        raise ValueError("alt too long for window")
    if right_end > len(reference):
        raise ValueError("insufficient right flank")

    left_flank = reference[left:i]
    right_flank = reference[right_start:right_end]
    alt_window = left_flank + alt + right_flank

    if len(alt_window) != width:
        raise ValueError("alternate window length mismatch")

    # Validate anchored REF matches reference exactly.
    if reference[i:i + len(ref)] != ref:
        raise ValueError("REF does not match reference")

    # For unequal-length alleles require shared first nucleotide (anchored simple indel).
    if len(ref) != len(alt):
        if ref[0] != alt[0]:
            raise ValueError("unequal-length alleles must share first nucleotide")

    return {
        "reference": ref_window,
        "alternate": alt_window,
        "window_start0": left + start0,
        "variant_offset0": i-left,
        "width": width,
        "assembly": assembly,
        "observed": False,
    }
