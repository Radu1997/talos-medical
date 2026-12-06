"""Map normalized labs to FHIR R4 Observation resources and a Bundle."""
from __future__ import annotations

import hashlib

from .loinc import UCUM


def lab_observation(lab):
    coding = [{"system": "http://loinc.org", "code": lab.code, "display": lab.display}]
    unit = UCUM.get(lab.unit, lab.unit)
    observation = {
        "resourceType": "Observation",
        "id": _observation_id(lab),
        "status": lab.status if lab.status in ("final", "preliminary", "corrected", "amended") else "final",
        "category": [{"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/observation-category",
            "code": "laboratory", "display": "Laboratory"}]}],
        "code": {"coding": coding, "text": lab.display},
        "subject": {"reference": "Patient/" + lab.subject_id},
        "valueQuantity": {
            "value": lab.value,
            "unit": unit,
            "system": "http://unitsofmeasure.org",
            "code": unit,
        },
    }
    if lab.effective_datetime:
        observation["effectiveDateTime"] = lab.effective_datetime
    if lab.reference_low is not None or lab.reference_high is not None:
        reference_range = {}
        if lab.reference_low is not None:
            reference_range["low"] = {"value": lab.reference_low}
        if lab.reference_high is not None:
            reference_range["high"] = {"value": lab.reference_high}
        observation["referenceRange"] = [reference_range]
    if lab.source:
        observation.setdefault("meta", {})["source"] = lab.source
    return observation


def labs_bundle(labs):
    entries = [{"fullUrl": "urn:uuid:" + _observation_id(lab), "resource": lab_observation(lab)}
               for lab in labs]
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}


def _observation_id(lab):
    raw = "|".join([lab.subject_id, lab.code, lab.effective_datetime or "", lab.source or ""])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:24]
