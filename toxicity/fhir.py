"""Map FAERS toxicity reports to FHIR R4 AdverseEvent resources."""
from __future__ import annotations

import hashlib


def _event_id(report, reaction, index):
    raw = "|".join([report.report_id, report.drug, reaction.get("term", ""), str(index)])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:24]


def _date(value):
    if len(value) == 8 and value.isdigit():
        return "%s-%s-%s" % (value[:4], value[4:6], value[6:])
    return None


def adverse_event(report, reaction, index=0):
    event = {
        "resourceType": "AdverseEvent",
        "id": _event_id(report, reaction, index),
        "actuality": "actual",
        "event": {
            "coding": [{"system": "http://www.meddra.org", "display": reaction.get("term", "")}],
            "text": reaction.get("term", ""),
        },
        "subject": {"reference": "Patient/faers-" + (report.report_id or "unknown")},
        "suspectEntity": [{"instance": {"display": report.drug}}],
        "seriousness": {"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/adverse-event-seriousness",
            "code": "serious" if report.serious else "non-serious"}]},
        "meta": {"source": "openFDA FAERS", "tag": [{"system": "urn:onkorag:indication", "display": report.indication}]},
        "extension": [{
            "url": "urn:onkorag:faers:reaction-outcome",
            "valueString": reaction.get("outcome", ""),
        }],
    }
    date = _date(report.received_date)
    if date:
        event["date"] = date
        event["recordedDate"] = date
    if report.age_years is not None:
        event["subject"]["display"] = "age %s, %s" % (report.age_years, report.sex)
    return event


def adverse_event_bundle(reports):
    entries = []
    for report in reports:
        for index, reaction in enumerate(report.reactions):
            entries.append({"resource": adverse_event(report, reaction, index)})
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}
