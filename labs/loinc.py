"""LOINC and UCUM mapping for the labs the exposure/toxicity layer consumes."""
from __future__ import annotations

# display -> (LOINC code, UCUM unit)
LOINC = {
    "hemoglobin": ("718-7", "g/dL"),
    "hematocrit": ("4544-3", "%"),
    "wbc": ("6690-2", "10*3/uL"),
    "platelets": ("777-3", "10*3/uL"),
    "neutrophils": ("26499-4", "10*3/uL"),
    "anc": ("26499-4", "10*3/uL"),
    "creatinine": ("2160-0", "mg/dL"),
    "egfr": ("62238-1", "mL/min/1.73m2"),
    "bilirubin": ("1975-2", "mg/dL"),
    "alt": ("1742-6", "U/L"),
    "ast": ("1920-8", "U/L"),
    "alp": ("6768-6", "U/L"),
    "albumin": ("1751-7", "g/dL"),
    "calcium": ("17861-6", "mg/dL"),
    "ldh": ("2532-0", "U/L"),
    "beta2_microglobulin": ("1952-2", "mg/L"),
    "beta_2_microglobulin": ("1952-2", "mg/L"),
    "psa": ("2857-1", "ng/mL"),
    "ca125": ("10334-1", "U/mL"),
    "glucose": ("2345-7", "mg/dL"),
}

UCUM = {
    "g/dL": "g/dL",
    "%": "%",
    "10*3/uL": "10*3/uL",
    "mg/dL": "mg/dL",
    "mL/min/1.73m2": "mL/min/1.73m2",
    "U/L": "U/L",
    "mg/L": "mg/L",
    "ng/mL": "ng/mL",
    "U/mL": "U/mL",
}


def lookup(key):
    """Return (LOINC, UCUM) for a normalized lab key, or None."""
    key = str(key).strip().lower().replace(" ", "_").replace("-", "_")
    return LOINC.get(key)
