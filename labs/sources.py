"""Lab source adapters and a source registry.

Only the local CSV adapter executes; credentialed and large public sources are
described in the registry with their access requirements so callers can decide
what to enable. No adapter fabricates values when a source is unavailable.
"""
from __future__ import annotations

import csv
from pathlib import Path

from .loinc import lookup
from .model import normalize_lab


def _num(text):
    if text is None or text == "":
        return None
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


class CsvLabSource:
    """Read a long-format lab CSV and normalize it.

    Default columns: subject_id, display, value, unit, [loinc_code, time,
    ref_low, ref_high, source]. ``display`` is the normalized key (see loinc.py).
    """

    def __init__(self, path, column_map=None):
        self.path = Path(path)
        self.column_map = column_map or {
            "subject_id": "subject_id", "display": "display", "value": "value",
            "unit": "unit", "code": "loinc_code", "time": "time",
            "low": "ref_low", "high": "ref_high", "source": "source",
        }

    def available(self):
        return self.path.is_file()

    def fetch(self):
        if not self.available():
            raise FileNotFoundError("lab CSV not found: " + str(self.path))
        rows = []
        with self.path.open("r", encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            for line in reader:
                try:
                    rows.append(self._row(line))
                except ValueError:
                    continue
        return rows

    def _row(self, line):
        mapping = self.column_map
        subject_id = (line.get(mapping["subject_id"]) or "").strip()
        display = (line.get(mapping["display"]) or "").strip().lower()
        code = (line.get(mapping.get("code") or "") or "").strip()
        if not code:
            resolved = lookup(display)
            code = resolved[0] if resolved else None
        if not code or not display:
            raise ValueError("missing code or display")
        value = _num(line.get(mapping["value"]))
        if value is None:
            raise ValueError("missing numeric value")
        unit = (line.get(mapping["unit"]) or "").strip()
        if not unit:
            unit = (lookup(display) or (None, None))[1] or ""
        return normalize_lab(
            subject_id, code, display, value, unit,
            effective_datetime=(line.get(mapping.get("time") or "") or "").strip(),
            reference_low=_num(line.get(mapping.get("low") or "")),
            reference_high=_num(line.get(mapping.get("high") or "")),
            source=(line.get(mapping.get("source") or "") or "csv").strip(),
        )


def registry():
    return [
        {"name": "csv_local", "kind": "executable",
         "access": "local file", "adapter": CsvLabSource,
         "note": "Long-format CSV with subject_id/display/value/unit columns."},
        {"name": "gdc_clinical", "kind": "public",
         "access": "GDC API (api.gdc.cancer.gov)",
         "adapter": None,
         "note": "TCGA clinical supplements contain sparse, baseline labs; use the Files API with data_category=clinical."},
        {"name": "mimic_iv", "kind": "credentials",
         "access": "PhysioNet credentialed download",
         "adapter": CsvLabSource,
         "note": "Dense time-stamped labs (chartevents/labevents); export to CSV, then use csv_local."},
        {"name": "cptac", "kind": "public",
         "access": "NCI PDC API", "adapter": None,
         "note": "Proteomics plus some clinical chemistry per case."},
        {"name": "beat_aml", "kind": "public",
         "access": "Figshare/Vizome", "adapter": None,
         "note": "AML registry with CBC/LDH panels."},
        {"name": "nhanes", "kind": "public",
         "access": "CDC downloads", "adapter": None,
         "note": "Population labs, not cancer-specific."},
        {"name": "fhir_server", "kind": "institutional",
         "access": "FHIR REST server", "adapter": None,
         "note": "Best source for treatment-time-matched labs."},
    ]
