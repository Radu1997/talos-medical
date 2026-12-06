"""Synthetic non-oncology observations for FHIR bundles.

These are generated laboratory values, not measurements. They carry an explicit
source-system tag and are never clinical evidence.
"""
from __future__ import annotations

import hashlib

LABS = (
    ("hemoglobin", "718-7", "g/dL", 11.0, 16.0, "Blood hemoglobin"),
    ("wbc", "6690-2", "10^3/uL", 4.0, 11.0, "Leukocytes"),
    ("platelets", "777-3", "10^3/uL", 150.0, 400.0, "Platelets"),
    ("creatinine", "2160-0", "mg/dL", 0.6, 1.1, "Creatinine"),
    ("alt", "1742-6", "U/L", 10.0, 40.0, "Alanine aminotransferase"),
    ("ast", "1920-5", "U/L", 10.0, 40.0, "Aspartate aminotransferase"),
    ("bilirubin", "1975-2", "mg/dL", 0.2, 1.2, "Total bilirubin"),
    ("glucose", "2345-7", "mg/dL", 70.0, 140.0, "Glucose"),
    ("sodium", "2951-2", "mmol/L", 135.0, 145.0, "Sodium"),
    ("potassium", "2823-3", "mmol/L", 3.5, 5.1, "Potassium"),
)


def _unit(value, low, high):
    fraction = int.from_bytes(hashlib.sha256(value.encode()).digest()[:8], "big") / 2**64
    return low + (high - low) * fraction


def observations(patient_id, effective_date):
    resources = []
    for name, loinc, unit, low, high, display in LABS:
        value = round(_unit(patient_id + "|" + name, low, high), 2)
        resource = {
            "resourceType": "Observation",
            "id": patient_id + "-lab-" + name,
            "status": "final",
            "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category",
                                      "code": "laboratory", "display": "Laboratory"}], "text": "Laboratory"}],
            "code": {"coding": [{"system": "http://loinc.org", "code": loinc, "display": display}], "text": display},
            "subject": {"reference": "Patient/" + patient_id},
            "effectiveDateTime": effective_date,
            "valueQuantity": {"value": value, "unit": unit, "system": "http://unitsofmeasure.org",
                              "code": {"g/dL": "g/dL", "10^3/uL": "10*3/uL", "mg/dL": "mg/dL",
                                       "U/L": "U/L", "mmol/L": "mmol/L"}[unit]},
            "referenceRange": [{"low": {"value": low, "unit": unit}, "high": {"value": high, "unit": unit}}],
            "meta": {"source": "urn:onkorag:source:non-oncology-lis",
                     "tag": [{"system": "urn:onkorag:evidence", "code": "synthetic"},
                             {"system": "urn:onkorag:release", "code": "clinical_release_false"},
                             {"system": "urn:onkorag:source", "code": "non_oncology_lis"},
                             {"system": "urn:onkorag:link", "code": "same_patient_false"},
                             {"system": "urn:onkorag:training", "code": "eligible_for_training_false"}]},
        }
        resources.append(resource)
    return resources
