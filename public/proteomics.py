"""CPTAC proteomics from a local gene x sample matrix (PDC 'gene-level' report or a `cptac`
package export). Download is left to the user because PDC requires accepting a data-use
agreement. Only a small, clinically interpretable protein panel is kept.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

PROTEIN_PANEL = ["ERBB2", "ESR1", "PGR", "EGFR", "MET", "AR", "CDK4", "CDK6", "MKI67", "CD274",
                 "MLH1", "MSH2", "MSH6", "PMS2", "PTEN", "TP53"]


def load_matrix(path: str | Path, case_id_map: dict[str, str] | None = None,
                panel: list[str] = PROTEIN_PANEL, delimiter: str = "\t") -> dict[str, dict[str, float]]:
    """Rows: genes (first column = symbol). Columns: sample/aliquot ids.
    case_id_map maps column ids -> GDC submitter_id (e.g. 'C3L-00104'). Returns {case: {gene: log2}}."""
    out: dict[str, dict[str, float]] = {}
    with open(path) as f:
        rdr = csv.reader(f, delimiter=delimiter)
        header = next(rdr)
        cols = [(case_id_map or {}).get(h, h) for h in header[1:]]
        for row in rdr:
            gene = row[0].split("|")[0].strip()
            if gene not in panel:
                continue
            for cid, val in zip(cols, row[1:]):
                try:
                    v = float(val)
                except ValueError:
                    continue
                if not math.isnan(v):
                    out.setdefault(cid, {})[gene] = v
    return out
