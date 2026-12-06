"""Extract structure features from Boltz outputs for the transfer model.

Reads the affinity JSON and CA pLDDT values from a fold directory. The output is
a joinable row keyed by drug and gene, intended to augment expression features
once a folding batch completes.
"""
from __future__ import annotations

import json
import math
from pathlib import Path


def parse_plddt(cif_text):
    values = []
    for line in cif_text.splitlines():
        if not line.startswith("ATOM "):
            continue
        parts = line.split()
        if len(parts) < 14 or parts[3] != "CA":
            continue
        try:
            value = float(parts[13])
        except (TypeError, ValueError):
            continue
        if math.isfinite(value):
            values.append(value)
    if not values:
        return None
    values.sort()
    return {"mean": sum(values) / len(values), "p10": values[max(0, int(len(values) * 0.1) - 1)]}


def _affinity(case_dir):
    matches = sorted(Path(case_dir).rglob("affinity_*.json"))
    if len(matches) != 1:
        return None
    payload = json.loads(matches[0].read_text(encoding="utf-8"))
    value = payload.get("affinity_pred_value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    probability = payload.get("affinity_probability_binary")
    if not isinstance(probability, (int, float)) or isinstance(probability, bool):
        probability = None
    return {"affinity_log10_uM": float(value), "probability": probability}


def load_case(case_dir):
    case_dir = Path(case_dir)
    summary_path = case_dir / "summary.json"
    if summary_path.is_file():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        cases = summary.get("cases") or []
        row = cases[0] if cases else {}
        drug = row.get("drug") or row.get("case_id")
        gene = row.get("gene")
    else:
        drug, gene = case_dir.parent.name, None
    cif = next(case_dir.rglob("*_model_0.cif"), None)
    plddt = parse_plddt(cif.read_text(encoding="utf-8", errors="replace")) if cif else None
    affinity = _affinity(case_dir)
    if plddt is None and affinity is None:
        return None
    return {"case_id": case_dir.name, "drug": drug, "gene": gene,
            "affinity_log10_uM": (affinity or {}).get("affinity_log10_uM"),
            "probability": (affinity or {}).get("probability"),
            "plddt_mean": (plddt or {}).get("mean"),
            "plddt_p10": (plddt or {}).get("p10")}


def load_features(root):
    rows = []
    for path in sorted(Path(root).glob("cases/*")):
        row = load_case(path)
        if row is not None:
            rows.append(row)
    return rows
