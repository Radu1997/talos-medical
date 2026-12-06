def variant_class(ref, alt):
    if len(ref) == 1 and len(alt) == 1:
        return "snv"
    if len(alt) > len(ref):
        return "insertion"
    return "deletion"
