"""Deterministic spot-level toy counts on an existing tissue geometry."""
import hashlib
import math
import random
import re
from datetime import date


CELL_TYPES = (
    "adipose", "fibroblast", "luminal_epithelial", "basal_myoepithelial",
    "endothelial", "immune", "tumour", "necrotic",
)
MARKERS = {
    "adipose": ("ADIPOQ", "PLIN1", "FABP4", "LEP"),
    "fibroblast": ("COL1A1", "COL3A1", "FAP", "PDGFRB"),
    "luminal_epithelial": ("KRT8", "KRT18", "ESR1", "PGR", "ERBB2"),
    "basal_myoepithelial": ("KRT5", "KRT14", "TP63", "ACTA2"),
    "endothelial": ("PECAM1", "VWF", "CDH5"),
    "immune": ("CD3D", "CD8A", "CD68", "LYZ", "MS4A1"),
    "tumour": ("KRT8", "KRT18", "EPCAM", "MKI67"),
    "necrotic": (),
}
TISSUE = {
    "adipose": "adipose",
    "fibroblast": "fibrous",
    "luminal_epithelial": "glandular",
    "basal_myoepithelial": "glandular",
    "endothelial": "vessel",
    "immune": "immune",
    "tumour": "tumour",
    "necrotic": "necrotic",
}


def _finite_nonnegative(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0)


def _validate_sample(sample):
    if not isinstance(sample, dict):
        raise ValueError("sample must be a dict")
    for field in ("patient", "specimen"):
        value = sample.get(field)
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", value):
            raise ValueError("invalid sample " + field)
    day = sample.get("day")
    if not isinstance(day, int) or isinstance(day, bool) or day < 0:
        raise ValueError("invalid sample day")
    value = sample.get("date")
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("invalid sample date")
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError("invalid sample date") from None


def _validate_composition(composition):
    if not isinstance(composition, dict) or set(composition) != set(CELL_TYPES):
        raise ValueError("composition cell types are incomplete")
    rows = None
    columns = None
    for cell_type in CELL_TYPES:
        matrix = composition[cell_type]
        if not isinstance(matrix, list) or not matrix or not isinstance(matrix[0], list) or not matrix[0]:
            raise ValueError("composition matrices must be nonempty")
        if rows is None:
            rows = len(matrix)
            columns = len(matrix[0])
        if len(matrix) != rows:
            raise ValueError("composition dimensions differ")
        for row in matrix:
            if not isinstance(row, list) or len(row) != columns:
                raise ValueError("composition matrix is not rectangular")
            for value in row:
                if not _finite_nonnegative(value):
                    raise ValueError("invalid composition value")
    return rows, columns


def _validate_expression(bulk_expression):
    if not isinstance(bulk_expression, dict) or not bulk_expression:
        raise ValueError("bulk expression must be nonempty")
    for gene, value in bulk_expression.items():
        if not isinstance(gene, str) or not re.fullmatch(r"[A-Z0-9]+", gene):
            raise ValueError("invalid gene symbol")
        if not _finite_nonnegative(value):
            raise ValueError("invalid bulk expression")
    return sorted(bulk_expression)


def _validate_references(reference_priors, genes):
    if not isinstance(reference_priors, dict):
        raise ValueError("reference priors must be a dict")
    selected = []
    for gene, prior in reference_priors.items():
        if gene not in genes or not isinstance(prior, dict):
            raise ValueError("invalid reference gene")
        for field in ("tumor_fraction_expressing", "stroma_fraction_expressing"):
            value = prior.get(field)
            if (not isinstance(value, (int, float)) or isinstance(value, bool)
                    or not math.isfinite(value) or not 0 <= value <= 1):
                raise ValueError("invalid reference fraction")
        selected.append(gene)
    return sorted(selected)


def _dominant_cell(composition, row, column):
    selected = CELL_TYPES[0]
    greatest = -1.0
    for cell_type in CELL_TYPES:
        value = composition[cell_type][row][column]
        if value > greatest:
            greatest = value
            selected = cell_type
    return selected


def generate_spatial_counts(sample, composition, bulk_expression, reference_priors):
    """Return one deterministic specimen-linked spot-by-gene count artifact."""
    _validate_sample(sample)
    rows, columns = _validate_composition(composition)
    genes = _validate_expression(bulk_expression)
    reference_genes = _validate_references(reference_priors, genes)
    seed_text = (sample["patient"] + "|" + str(sample["day"]) + "|"
                 + sample["date"] + "|" + sample["specimen"])
    seed = int(hashlib.sha256(seed_text.encode("utf-8")).hexdigest()[:16], 16)
    rng = random.Random(seed)
    sample_id = sample["specimen"] + "-spatial"
    spots = []
    for row in range(rows):
        for column in range(columns):
            cell_type = _dominant_cell(composition, row, column)
            weights = []
            for gene in genes:
                marker_factor = 4.0 if gene in MARKERS[cell_type] else 0.15
                if cell_type == "necrotic":
                    marker_factor = 0.05
                reference_factor = 1.0
                if gene in reference_genes:
                    prior = reference_priors[gene]
                    if cell_type == "tumour":
                        reference_factor = 0.25 + 2.0 * prior["tumor_fraction_expressing"]
                    elif cell_type in ("fibroblast", "immune"):
                        reference_factor = 0.25 + 2.0 * prior["stroma_fraction_expressing"]
                weight = (0.2 + min(8.0, bulk_expression[gene])) * marker_factor * reference_factor
                weights.append(weight)
            total = sum(weights)
            counts = []
            for weight in weights:
                expected = 96.0 * weight / total
                whole = int(expected)
                count = whole + (1 if rng.random() < expected - whole else 0)
                counts.append(count)
            spots.append({
                "spot_id": sample_id + "-r" + ("%03d" % row) + "c" + ("%03d" % column),
                "row": row,
                "column": column,
                "x": float(column),
                "y": float(row),
                "cell_type": cell_type,
                "tissue_class": TISSUE[cell_type],
                "counts": counts,
            })
    return {
        "schema": "talos.spatial-transcriptomics.v1",
        "sample_id": sample_id,
        "patient": sample["patient"],
        "day": sample["day"],
        "date": sample["date"],
        "specimen": sample["specimen"],
        "genes": genes,
        "reference_genes": reference_genes,
        "spots": spots,
    }
