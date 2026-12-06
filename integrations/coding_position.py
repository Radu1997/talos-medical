def validate_coding_position(consequence, cds):
    if not isinstance(consequence, dict):
        raise ValueError("consequence must be a dict")
    if not isinstance(cds, str):
        raise ValueError("cds must be a string")
    if len(cds) == 0:
        raise ValueError("cds must be nonempty")
    if cds != cds.upper():
        raise ValueError("cds must be uppercase")
    for ch in cds:
        if ch not in "ACGT":
            raise ValueError("cds must contain only ACGT")
    if len(cds) % 3 != 0:
        raise ValueError("cds length must be divisible by 3")

    if "cds_start" not in consequence:
        raise ValueError("cds_start required")
    if "cds_end" not in consequence:
        raise ValueError("cds_end required")
    if "protein_start" not in consequence:
        raise ValueError("protein_start required")
    if "strand" not in consequence:
        raise ValueError("strand required")

    cds_start = consequence["cds_start"]
    cds_end = consequence["cds_end"]
    protein_start = consequence["protein_start"]
    strand = consequence["strand"]

    if isinstance(cds_start, bool) or not isinstance(cds_start, int):
        raise ValueError("cds_start must be int non-bool")
    if isinstance(cds_end, bool) or not isinstance(cds_end, int):
        raise ValueError("cds_end must be int non-bool")
    if isinstance(protein_start, bool) or not isinstance(protein_start, int):
        raise ValueError("protein_start must be int non-bool")
    if isinstance(strand, bool) or not isinstance(strand, int):
        raise ValueError("strand must be int non-bool")

    if cds_start != cds_end:
        raise ValueError("cds_start and cds_end must be equal")
    if cds_start < 1 or cds_start > len(cds):
        raise ValueError("cds_start out of range")

    expected_protein = (cds_start - 1) // 3 + 1
    if protein_start != expected_protein:
        raise ValueError("protein_start inconsistent with cds_start")

    if "protein_end" in consequence:
        protein_end = consequence["protein_end"]
        if isinstance(protein_end, bool) or not isinstance(protein_end, int):
            raise ValueError("protein_end must be int non-bool")
        if protein_end != protein_start:
            raise ValueError("protein_end must equal protein_start")

    if strand not in (-1, 1):
        raise ValueError("strand must be -1 or 1")

    return {
        "cds_index": cds_start - 1,
        "protein_position": protein_start,
        "strand": strand,
    }
