import math


def _is_number(x):
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    if isinstance(x, float):
        return True
    return False


def _valid_score(x):
    if not _is_number(x):
        return False
    if not math.isfinite(x):
        return False
    if x < 0:
        return False
    if x > 100:
        return False
    return True


def _valid_pae_value(x):
    if not _is_number(x):
        return False
    if not math.isfinite(x):
        return False
    if x < 0:
        return False
    return True


def _make_bins(n, k):
    bins = []
    i = 0
    while i < k:
        start = i * n // k
        end = (i + 1) * n // k
        bins.append([start, end])
        i = i + 1
    return bins


def _bin_mean(values, start, end):
    total = 0.0
    count = 0
    j = start
    while j < end:
        v = values[j]
        if v is not None:
            total = total + v
            count = count + 1
        j = j + 1
    if count == 0:
        return None
    return total / count


def _pae_block_mean(matrix, rstart, rend, cstart, cend):
    total = 0.0
    count = 0
    r = rstart
    while r < rend:
        row = matrix[r]
        c = cstart
        while c < cend:
            total = total + row[c]
            count = count + 1
            c = c + 1
        r = r + 1
    if count == 0:
        return None
    return total / count


def _pae_valid(matrix, n):
    if n <= 0:
        return False
    if not isinstance(matrix, list):
        return False
    if len(matrix) != n:
        return False
    r = 0
    while r < n:
        row = matrix[r]
        if not isinstance(row, list):
            return False
        if len(row) != n:
            return False
        c = 0
        while c < n:
            if not _valid_pae_value(row[c]):
                return False
            c = c + 1
        r = r + 1
    return True


def summarize_uncertainty(backbone, pae, max_bins=64):
    if not isinstance(backbone, list):
        raise ValueError("backbone must be a list")
    if isinstance(max_bins, bool):
        raise ValueError("max_bins must be an integer")
    if not isinstance(max_bins, int):
        raise ValueError("max_bins must be an integer")
    if max_bins < 1 or max_bins > 256:
        raise ValueError("max_bins must be between 1 and 256")

    n = len(backbone)
    k = n
    if max_bins < k:
        k = max_bins

    bins = _make_bins(n, k)

    scores = []
    i = 0
    while i < n:
        entry = backbone[i]
        value = None
        if isinstance(entry, dict):
            if "plddt" in entry:
                candidate = entry["plddt"]
                if _valid_score(candidate):
                    value = float(candidate)
        scores.append(value)
        i = i + 1

    valid_count = 0
    total = 0.0
    i = 0
    while i < n:
        v = scores[i]
        if v is not None:
            total = total + v
            valid_count = valid_count + 1
        i = i + 1

    if n == 0:
        plddt_status = "unavailable"
    elif valid_count == n:
        plddt_status = "available"
    elif valid_count == 0:
        plddt_status = "unavailable"
    else:
        plddt_status = "partial"

    if valid_count == 0:
        mean = None
    else:
        mean = total / valid_count

    bin_values = []
    i = 0
    while i < k:
        start = bins[i][0]
        end = bins[i][1]
        bin_values.append(_bin_mean(scores, start, end))
        i = i + 1

    plddt_out = {
        "status": plddt_status,
        "values": bin_values,
        "mean": mean,
        "valid_count": valid_count,
    }

    if _pae_valid(pae, n):
        pae_matrix = []
        i = 0
        while i < k:
            rstart = bins[i][0]
            rend = bins[i][1]
            row_out = []
            j = 0
            while j < k:
                cstart = bins[j][0]
                cend = bins[j][1]
                row_out.append(_pae_block_mean(pae, rstart, rend, cstart, cend))
                j = j + 1
            pae_matrix.append(row_out)
            i = i + 1
        pae_out = {
            "status": "available",
            "matrix": pae_matrix,
            "units": "angstrom",
        }
    else:
        pae_out = {
            "status": "unavailable",
            "matrix": [],
            "units": "angstrom",
        }

    interpretation = (
        "Single-variant prediction on canonical background; "
        "unknown phase and full haplotype context; "
        "model confidence, not clinical certainty."
    )

    return {
        "bins": bins,
        "plddt": plddt_out,
        "pae": pae_out,
        "interpretation": interpretation,
    }
