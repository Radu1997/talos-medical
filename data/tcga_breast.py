"""TCGA breast PanCancer Atlas study records mapped to FHIR R4."""
from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from urllib.parse import urlsplit

from onkorag.fhir.profiles import LOINC, ONKO, MTB
from onkorag.public.mapping import ICD10_WHO, ICDO3

STUDY = "brca_tcga_pan_can_atlas_2018"
SOURCE = f"https://www.cbioportal.org/study/summary?id={STUDY}"
API = f"https://www.cbioportal.org/api/studies/{STUDY}"
BASE = "https://onkorag.local/fhir/"
INDEX = "onkorag-tcga-brca-fhir-v1"


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def ref(kind, rid):
    return {"reference": f"{kind}/{rid}"}


def concept(code, label=None, system=API + "/clinical-attributes"):
    return {"coding": [{"system": system, "code": str(code)}], "text": label or str(code)}


def loinc(key):
    return concept(LOINC[key], system="http://loinc.org")


def slide_matches(slides, source, owners):
    import pyarrow.parquet as pq
    fields = ["SeriesInstanceUID", "ContainerIdentifier", "staining_usingSubstance_CodeMeaning"]
    catalog = {r["SeriesInstanceUID"]: r for r in pq.read_table(source / "sm_index.parquet", columns=fields).to_pylist()}
    for slide in slides:
        url = urlsplit(slide["url"])
        match = re.fullmatch(r"/slim/studies/([\d.]+)/series/([\d.]+)", url.path)
        if url.hostname != "viewer.imaging.datacommons.cancer.gov" or not match:
            raise ValueError("Unexpected IDC viewer URL")
        study, series = match.groups()
        row = catalog[series]
        barcode = row["ContainerIdentifier"]
        stains = row["staining_usingSubstance_CodeMeaning"]
        if barcode[:12] != slide["patientId"] or not {"hematoxylin stain", "water soluble eosin stain"} <= set(stains):
            raise ValueError("IDC patient or stain mismatch")
        slide.update(dicomStudy=study, series=series, barcode=barcode)
        if owners.get(barcode[:15]) == slide["patientId"]:
            slide["sampleId"] = barcode[:15]


def resources(pid, data, attributes):
    subject = ref("Patient", pid)
    def resource(kind, rid, profile=None, **fields):
        meta = {"source": SOURCE}
        if profile:
            meta["profile"] = [profile]
        return {"resourceType": kind, "id": rid, "meta": meta, **fields}

    def specimen_id(sid):
        return sid.replace("_", ".")

    patient_fields = {r["clinicalAttributeId"]: r["value"] for r in data["patient_data"]}
    yield resource("Patient", pid, identifier=[{"system": API + "/patients", "value": pid}])
    diagnosis = pid + "-primary"
    dx = patient_fields.get("ICD_10")
    site = patient_fields.get("ICD_O_3_SITE")
    yield resource("Condition", diagnosis, ONKO + "mii-pr-onko-diagnose-primaertumor", subject=subject,
                   code=concept(dx, system=ICD10_WHO) if dx else {"text": "Breast invasive carcinoma"},
                   **({"bodySite": [concept(site, system=ICDO3)]} if site else {}))
    tnm = [{"code": loinc("p" + axis), "valueCodeableConcept": concept(patient_fields[key])}
           for axis in "TNM" if (key := f"PATH_{axis}_STAGE") in patient_fields]
    if tnm:
        stage = patient_fields.get("AJCC_PATHOLOGIC_TUMOR_STAGE")
        yield resource("Observation", pid + "-tnm", ONKO + "mii-pr-onko-tnm-klassifikation",
                       subject=subject, status="final", component=tnm,
                       code=concept("21908-9", "Pathologic TNM", "http://loinc.org"),
                       **({"valueString": stage} if stage else {}))
    for row in data["samples"]:
        sid = row["sampleId"]
        yield resource("Specimen", specimen_id(sid), subject=subject,
                       identifier=[{"system": API + "/samples", "value": sid}],
                       type={"text": row["sampleType"]})
    for row in data["patient_data"] + data["sample_data"]:
        key, val = row["clinicalAttributeId"], row["value"]
        sid = row.get("sampleId")
        rid = specimen_id(sid) if sid else pid
        fields = {"specimen": ref("Specimen", rid)} if sid else {}
        if attributes[key]["datatype"] == "NUMBER" and re.fullmatch(r"-?\d+(\.\d+)?", val):
            quantity = {"value": float(val)}
            unit = "mo" if key.endswith("_MONTHS") else {"AGE": "a", "WEIGHT": "kg"}.get(key)
            if unit:
                quantity.update(system="http://unitsofmeasure.org", code=unit, unit=unit)
            fields["valueQuantity"] = quantity
        else:
            fields["valueString"] = val
        profile = {"ICD_O_3_HISTOLOGY": ONKO + "mii-pr-onko-histologie-icdo3",
                   "GRADE": ONKO + "mii-pr-onko-grading"}.get(key)
        if key == "ICD_O_3_HISTOLOGY":
            fields = {"valueCodeableConcept": concept(val, system=ICDO3)}
        yield resource("Observation", rid + "-" + key.replace("_", "-"), profile, status="final",
                       subject=subject, code=concept(key, attributes[key]["displayName"]), **fields)

    for row in data["slides"]:
        yield resource("DocumentReference", "he-" + hashlib.sha256(row["series"].encode()).hexdigest()[:24], status="current",
                       type={"text": "Hematoxylin and eosin slide"}, subject=subject,
                       identifier=[{"system": "urn:dicom:uid", "value": "urn:oid:" + row["series"]}],
                       **({"context": {"related": [ref("Specimen", row["sampleId"])]}} if row.get("sampleId") else {}),
                       content=[{"attachment": {"url": row["url"], "title": row["barcode"]}}])

    for row in data["mutations"]:
        parts = [("gene", row["gene"]["hugoGeneSymbol"]), ("chrom", row.get("chr")),
                 ("start", row.get("startPosition")), ("ref", row.get("referenceAllele")),
                 ("alt", row.get("variantAllele")), ("hgvs_p", row.get("proteinChange"))]
        components = [{"code": loinc(k), "valueString": str(v)} for k, v in parts if v is not None and v != ""]
        for key in ("ncbiBuild", "mutationType", "refseqMrnaId", "endPosition", "tumorAltCount", "tumorRefCount"):
            if row.get(key) is not None and row[key] != "":
                components.append({"code": concept(key, system=API + "/molecular-profiles"), "valueString": str(row[key])})
        yield resource("Observation", "var-" + row["_id"], MTB + "mii-pr-mtb-variante", status="final", subject=subject,
                       specimen=ref("Specimen", specimen_id(row["sampleId"])), code=loinc("variant"),
                       valueString=row.get("mutationType") or "Sequence variant", component=components)

    activities = []
    for row in sorted(data["events"], key=lambda r: (r.get("startNumberOfDaysSinceDiagnosis", 0), r["_id"])):
        category = row["eventType"]
        attrs = {a["key"]: a["value"] for a in row["attributes"]}
        code = concept(category, system=API + "/clinical-events")
        components = [{"code": concept(k, system=API + "/clinical-events"), "valueString": v}
                      for k, v in attrs.items() if v]
        for k in ("startNumberOfDaysSinceDiagnosis", "endNumberOfDaysSinceDiagnosis"):
            if k in row:
                components.append({"code": concept(k, system=API + "/clinical-events"), "valueInteger": row[k]})
        eid = "event-" + row["_id"]
        yield resource("Observation", eid, status="final", subject=subject, code=code, component=components)
        if category in ("Treatment", "Surgery"):
            label = " · ".join(filter(None, (attrs.get("TREATMENT_TYPE"), attrs.get("AGENT"),
                                              attrs.get("SURGERY_DETAILS")))) or category
            activities.append({"outcomeReference": [ref("Observation", eid)],
                               "detail": {"status": "unknown", "description": label}})
    if activities:
        yield resource("CarePlan", pid + "-history", status="unknown", intent="plan", subject=subject,
                       title="Recorded treatment history", addresses=[ref("Condition", diagnosis)],
                       description="Retrospective mapping of treatments recorded by TCGA. "
                                   "Dates are expressed as days from diagnosis in the linked events.",
                       activity=activities)


def group_source(source):
    def read(key):
        return json.loads((source / (key + ".json")).read_text(encoding="utf-8-sig"))

    patients = {r["patientId"]: defaultdict(list) for r in read("patients")}
    owners = {r["sampleId"]: r["patientId"] for r in read("samples")}
    study = read("study")
    if study["studyId"] != STUDY or len(owners) != study["allSampleCount"]:
        raise ValueError("Incomplete TCGA specimen list")
    for key in ("samples", "patient_data", "sample_data", "slides", "events", "mutations"):
        rows = read("viewers" if key == "slides" else key)
        if key == "slides":
            slide_matches(rows, source, owners)
        occurrences = defaultdict(int)
        for row in rows:
            pid = row["patientId"]
            if row["studyId"] != STUDY or ("sampleId" in row and owners.get(row["sampleId"]) != pid):
                raise ValueError("Cross-study or cross-patient reference")
            if key in ("events", "mutations"):
                digest = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()[:24]
                occurrences[digest] += 1
                row["_id"] = f"{digest}-{occurrences[digest]}"
            patients[pid][key].append(row)
    return patients, {r["clinicalAttributeId"]: r for r in read("attributes")}
