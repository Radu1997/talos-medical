def classify_variant(ref_aa, alt_aa):
    if ref_aa == alt_aa:
        return "synonymous"
    if alt_aa == "*":
        return "nonsense"
    return "missense"
