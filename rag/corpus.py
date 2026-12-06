"""Knowledge corpus: guidelines (e.g. S3-Leitlinien), evidence DBs (CIViC), trial registries.

Deliberately contains NO patient records: retrieving other patients' cases into a prompt is a
disclosure of their health data and a membership-inference surface.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str            # e.g. "S3-LL Kolorektales Karzinom v2.x, Kap. 8.2"
    text: str
    entity: str = "*"      # ICD-10 3-char or '*'
    therapy_codes: tuple[str, ...] = field(default_factory=tuple)
    evidence_level: str | None = None
    source_type: str = "literature"  # guideline, clinical_study, observed_treatment, patient_fhir
    publication_date: str | None = None
    histology: tuple[str, ...] = field(default_factory=tuple)
    stages: tuple[str, ...] = field(default_factory=tuple)
    biomarkers: tuple[str, ...] = field(default_factory=tuple)
    population_match: str = "unknown"
    evidence_quality: str | None = None
    treatment_line: str | None = None
    required_criteria: tuple[dict, ...] = field(default_factory=tuple)
    exclusionary_criteria: tuple[dict, ...] = field(default_factory=tuple)
    regimen: dict | None = None


def load_jsonl(path: str | Path) -> list[Chunk]:
    out = []
    for line in Path(path).read_text().splitlines():
        if line.strip():
            d = json.loads(line)
            d["therapy_codes"] = tuple(d.get("therapy_codes", []))
            for key in ("histology", "stages", "biomarkers"):
                d[key] = tuple(d.get(key, []))
            for key in ("required_criteria", "exclusionary_criteria"):
                d[key] = tuple(d.get(key, []))
            out.append(Chunk(**d))
    return out
