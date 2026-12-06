"""Publish predicted imaging series with their source geometry and model lineage."""
from datetime import datetime
from pathlib import Path
import re
import math

from onkorag.research.atomic_io import write_json
from onkorag.workflows.bridge_store import read_json


def files(folder):
    manifest = folder/"volumes.json"
    if not manifest.exists():
        return []
    paths = [manifest,folder/"inputs.json",folder/"checkpoint.json"]
    for row in read_json(manifest)["series"]:
        case = row["case"]
        if not re.fullmatch(r"series_[0-9]+",case) or row["receipt"]!=case+".json":
            raise ValueError("Invalid pilot case identifier")
        paths.extend([folder/row["receipt"],folder/(case+".nii.gz")])
    return paths


def publish(folder, out, digest):
    if not files(folder):
        return {"status":"awaiting_masks","evidence_class":"predicted","clinical_release":False}
    study = read_json(folder/"volumes.json")
    model = read_json(folder/"checkpoint.json")
    if any(v["evidence_class"]!="predicted" or v["clinical_release"] is not False for v in (study, model)):
        raise ValueError("Expected research segmentation predictions")
    inputs = read_json(folder/"inputs.json")
    cases = {c["case"]:c for c in inputs}
    if len(cases)!=len(inputs):
        raise ValueError("Duplicate input series")
    origins={}
    for c in inputs:
        day=datetime.strptime(c["date"],"%Y%m%d")
        origins[c["patient"]]=min(origins.get(c["patient"],day),day)
    seen=set()
    rows=[]
    for row in study["series"]:
        case=cases[row["case"]]
        marker=(case["patient"],case["study_uid"])
        if marker in seen:
            raise ValueError("Duplicate imaging visit")
        seen.add(marker)
        receipt=read_json(folder/row["receipt"])
        mask=folder/(row["case"]+".nii.gz")
        day=(datetime.strptime(case["date"],"%Y%m%d")-origins[case["patient"]]).days
        if (receipt["identity"]["model"]!=model or receipt["identity"]["case"]!=case
                or digest(mask)!=receipt["mask_sha256"] or row["patient"]!=case["patient"]
                or row["day_from_first_scan"]!=day or type(receipt["voxels"]) is not int or receipt["voxels"]<0
                or not math.isclose(receipt["voxels"]*case["voxel_mm3"],row["volume_mm3"])
                or receipt["tumor_mm3"]!=row["volume_mm3"]):
            raise ValueError("Inconsistent MRI mask receipt")
        rows.append({**row,"study_uid":case["study_uid"],"source_mask":str(mask),
                     "mask_sha256":receipt["mask_sha256"]})
    if study["status"] not in ("complete","partial") or (study["status"]=="complete" and len(rows)!=len(inputs)):
        raise ValueError("Mask completeness disagrees with the source inventory")
    write_json(out/"predicted-volumes.json",{"evidence_class":"predicted","clinical_release":False,
                                             "model":model,"series":rows})
    write_json(out/"inputs.json", inputs)
    return {"status":study["status"],"evidence_class":"predicted","clinical_release":False,
            "visits":len(rows),"patients":len({r["patient"] for r in rows}),"intended_visits":len(inputs)}
