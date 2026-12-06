"""Genomics.

ActionabilityEncoder (implemented): looks up variants in a LOCAL curated actionability table
(e.g. a CIViC export, or OncoKB if your licence allows). This is the signal MTBs actually use.

VariantEffect scorers (hooks): AlphaGenome is an external API -> blocked by EgressPolicy unless
explicitly allow-listed after a DPIA. Evo 2 can run on-prem but needs large GPUs.
Both score *regulatory / pathogenicity* effects, not drug response.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from onkorag.core.domain import PatientCase, Variant
from onkorag.privacy.egress import EgressPolicy
from onkorag.encoders.base import ModalityEncoder

LEVELS = {"1": 4, "2": 3, "3A": 2, "3B": 1, "4": 1, "R1": -2, "R2": -1}


@dataclass(frozen=True)
class ActionabilityRule:
    gene: str
    alteration: str      # regex on HGVS p. (e.g. "V600E", "G12C", ".*" for any)
    entity: str          # ICD-10 3-char or "*"
    therapy_code: str    # oBDS code the evidence points to (ZS, IM, ...)
    drug_class: str
    level: str           # OncoKB-style level


def load_rules(path: str | Path) -> list[ActionabilityRule]:
    with open(path) as f:
        return [ActionabilityRule(**row) for row in csv.DictReader(f)]


def match(rules: list[ActionabilityRule], v: Variant, entity: str) -> list[ActionabilityRule]:
    out = []
    for r in rules:
        if r.gene != v.gene or r.entity not in ("*", entity):
            continue
        if re.search(r.alteration, v.hgvs_p or ""):
            out.append(r)
    return out


class ActionabilityEncoder(ModalityEncoder):
    name = "genomics"

    def __init__(self, rules: list[ActionabilityRule], therapy_codes=("ZS", "IM", "HO", "CH")):
        self.rules, self.codes = rules, list(therapy_codes)
        self.dim = len(self.codes) + 2

    def available(self, case: PatientCase) -> bool:
        return bool(case.variants) or bool(case.biomarkers)

    def _encode(self, case: PatientCase) -> np.ndarray:
        best = dict.fromkeys(self.codes, 0.0)
        for v in case.variants:
            for r in match(self.rules, v, case.entity):
                if r.therapy_code in best:
                    best[r.therapy_code] = max(best[r.therapy_code], LEVELS.get(r.level, 0))
        tmb = _to_float(case.biomarkers.get("TMB"))
        msi_h = 1.0 if "MSI-H" in case.biomarkers.values() else 0.0
        return np.array([best[c] for c in self.codes] + [np.log1p(tmb or 0.0), msi_h])


def _to_float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


class VariantEffectScorer(Protocol):
    def score(self, v: Variant) -> float | None: ...


class AlphaGenomeScorer:
    """Skeleton. Sends variant coordinates to Google's API -> requires DPIA + allow-listing."""

    def __init__(self, api_url: str, api_key: str, egress: EgressPolicy):
        egress.check(api_url)  # raises unless deliberately allowed
        self.api_url, self.api_key = api_url, api_key

    def score(self, v: Variant) -> float | None:  # pragma: no cover
        raise NotImplementedError("wire up the official alphagenome client here")
