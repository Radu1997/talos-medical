"""Generate a fully synthetic, internally linked patient cohort with physics-aware trajectories."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from onkorag.integrations.synthetic_physics import kinetic_burden
from onkorag.workflows.biochemical_response import biochemical_effect
from onkorag.workflows.non_oncology_observations import observations

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/synthetic-patient-cohort-1000"
DECODER = ROOT / "data/models/cellgemma-decoder/controls_sample.json"
CELLGEMMA = ROOT / "experiments/composite-molecular-trajectories/source-recovery/cellgemma-paclitaxel-reference.json"
DAYS = (0, 21, 84, 150)
PARAMETERS = {
    "beta_A": 0.08, "beta_B": 0.6, "beta_M": 0.1, "B_bar": 0.5582,
    "shrinking_fraction": 0.8, "decay": 2.0, "growth": 0.2, "horizon": 150.0,
    "pcr_ratio": 0.45, "rcb_bins": [0.50, 0.60, 0.75],
}


def unit(*parts):
    data = "|".join(str(part) for part in parts).encode()
    return int.from_bytes(hashlib.sha256(data).digest()[:8], "big") / 2**64


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def synthetic_patient(index, genes, signature):
    patient = f"SYN-{index:05d}"
    baseline = 1.5 + 120.0 * unit("base", patient) ** 2
    hr = unit("hr", patient) > 0.45
    her2 = unit("her2", patient) > 0.82
    grade = 1 + int(unit("grade", patient) * 3)
    a_value = -1.5 + 3.0 * unit("A", patient) if unit("A_present", patient) > 0.20 else None
    b_value = 0.45 + 0.45 * unit("B", patient) if unit("B_present", patient) > 0.15 else None
    rna = np.maximum(0.0, np.array(
        [0.01 + 1.4 * unit("rna", patient, gene) for gene in genes], dtype=np.float32))
    if hr:
        rna[:64] += 0.25
    if her2:
        rna[64:128] += 0.35
    if a_value is not None:
        rna[128:256] += 0.08 * a_value
    rna = np.maximum(0.0, rna)
    centered = rna - rna.mean()
    denominator = float(np.linalg.norm(centered) * np.linalg.norm(signature))
    m_value = float(np.dot(centered, signature) / denominator) if denominator > 0 else 0.0
    molecular = biochemical_effect(a_value, b_value, m_value)
    decay = PARAMETERS["decay"] * math.exp(molecular)
    growth = PARAMETERS["growth"] * math.exp(-molecular)
    visits = [{"day": day, "date": (date(2020, 1, 1) + timedelta(days=day)).isoformat(),
               "ftv_cm3": kinetic_burden(day, baseline, PARAMETERS["horizon"],
                                         PARAMETERS["shrinking_fraction"], decay, growth)}
              for day in DAYS]
    ratio = visits[2]["ftv_cm3"] / baseline
    exposure = [{"day": day, "agent": "paclitaxel", "dose_uM": 0.5, "synthetic": True}
                for day in (0, 21, 42)]
    total_dose = sum(row["dose_uM"] for row in exposure)
    pcr = bool(ratio < PARAMETERS["pcr_ratio"])
    rcb = 0 if pcr else next((i + 1 for i, cut in enumerate(PARAMETERS["rcb_bins"]) if ratio < cut), 4)
    toxicity = min(4, max(1, int(round(total_dose + (b_value if b_value is not None else 0.55)
                                            + (a_value if a_value is not None else 0.0)))))
    outcomes = {"pCR": pcr, "RCB_class": rcb, "toxicity_grade": toxicity,
                "outcome_source": "deterministic_simulation", "outcome_status": "synthetic"}
    record = {
        "synthetic_person_id": patient,
        "synthetic_person": True, "same_patient": False,
        "eligible_for_training": False, "clinical_release": False,
        "rna_index": index, "baseline_ftv_cm3": baseline,
        "pathology": {"er": "Positive" if hr else "Negative",
                      "pr": "Positive" if unit("pr", patient) > 0.5 else "Negative",
                      "her2": "Positive" if her2 else "Negative", "grade": str(grade)},
        "regimen": "paclitaxel-veliparib-carboplatin",
        "exposure_schedule": exposure,
        "regimen_components": [
            {"agent": "paclitaxel", "schedule": "days 0, 21, 42 at 0.5 uM", "synthetic": True},
            {"agent": "veliparib", "schedule": "not_modeled", "reason": "no concentration/exposure"},
            {"agent": "carboplatin", "schedule": "not_modeled", "reason": "no concentration/exposure"},
        ],
        "molecular_features": {
            "A_alphagenome_synthetic": a_value, "B_boltz_synthetic": b_value,
            "M_cellgemma_reference": m_value,
            "A_available": a_value is not None, "B_available": b_value is not None,
            "M_shared": False,
            "M_feature_class": "CellGemma paclitaxel reference signature projected onto synthetic RNA; not a full model generation",
            "biochemical_effect": molecular,
            "coefficient_source": "shared_biochemistry_assumption", "feature_source": "synthetic_patient_projection",
        },
        "kinetics": {"decay": decay, "growth": growth, "horizon": PARAMETERS["horizon"],
                     "shrinking_fraction": PARAMETERS["shrinking_fraction"]},
        "visits": visits, "outcomes": outcomes,
        "rna_reference": "rna.npz#row=" + str(index),
    }
    return record, rna


def main(n=1000):
    genes = [gene.upper() for gene in json.loads(DECODER.read_bytes())["tahoe"]["genes"]]
    reference = json.loads(CELLGEMMA.read_bytes())
    signature = np.zeros(len(genes), dtype=np.float32)
    axis = {gene: i for i, gene in enumerate(genes)}
    source = json.loads((ROOT / "experiments/composite-molecular-trajectories/source-recovery/paclitaxel-dose-check.json").read_bytes())
    for row in source["rows"]:
        index = axis.get(row["gene"].upper())
        if index is not None:
            signature[index] = float(row["withheld_middle"])
    signature -= signature.mean()
    signature /= max(float(np.linalg.norm(signature)), 1e-12)
    OUT.mkdir(parents=True, exist_ok=True)
    records, timeline, rna = [], [], np.zeros((n, len(genes)), dtype=np.float32)
    for index in range(n):
        record, rna_row = synthetic_patient(index, genes, signature)
        rna[index] = rna_row
        records.append(record)
        for visit in record["visits"]:
            timeline.append({"synthetic_person_id": record["synthetic_person_id"],
                             "day": visit["day"], "date": visit["date"],
                             "ftv_cm3": visit["ftv_cm3"], "synthetic_person": True,
                             "same_patient": False, "eligible_for_training": False,
                             "clinical_release": False})
    np.savez_compressed(OUT / "rna.npz", expression=rna, genes=np.array(genes),
                        synthetic_person_id=np.array([row["synthetic_person_id"] for row in records]))
    write = lambda name, rows: (OUT / name).write_text(
        "".join(canonical(row) + "\n" for row in rows), encoding="utf-8")
    write("cohort.jsonl", records)
    write("timeline.jsonl", timeline)
    bundles = []
    for record in records:
        person = record["synthetic_person_id"]
        entry = [
            {"fullUrl": "urn:uuid:" + person, "resource": {"resourceType": "Patient", "id": person}},
            {"fullUrl": "urn:uuid:synthetic-study", "resource": {"resourceType": "ResearchStudy",
                                                                 "id": "synthetic-study", "status": "completed"}},
            {"fullUrl": "urn:uuid:" + person + "-subject", "resource": {
                "resourceType": "ResearchSubject", "id": person + "-subject",
                "individual": {"reference": "Patient/" + person},
                "study": {"reference": "ResearchStudy/synthetic-study"}}},
            {"fullUrl": "urn:uuid:" + person + "-rna", "resource": {
                "resourceType": "Specimen", "id": person + "-rna",
                "subject": {"reference": "Patient/" + person},
                "collection": {"collectedDateTime": record["visits"][0]["date"]}}},
            {"fullUrl": "urn:uuid:" + person + "-seq", "resource": {
                "resourceType": "MolecularSequence", "id": person + "-seq",
                "subject": {"reference": "Patient/" + person},
                "specimen": {"reference": "Specimen/" + person + "-rna"},
                "type": "rna", "coordinateSystem": 0,
                "note": [{"text": "synthetic RNA row " + str(record["rna_index"]) + " in rna.npz"}]}},
        ]
        for visit in record["visits"]:
            entry.append({"fullUrl": "urn:uuid:" + person + "-ftv-" + str(visit["day"]), "resource": {
                "resourceType": "Observation", "id": person + "-ftv-" + str(visit["day"]),
                "status": "preliminary", "subject": {"reference": "Patient/" + person},
                "effectiveDateTime": visit["date"], "code": {"text": "synthetic FTV"},
                "valueQuantity": {"value": visit["ftv_cm3"], "unit": "cm3"}}})
        for exposure in record["exposure_schedule"]:
            day = exposure["day"]
            entry.append({"fullUrl": "urn:uuid:" + person + "-med-" + str(day), "resource": {
                "resourceType": "MedicationAdministration", "id": person + "-med-" + str(day),
                "status": "completed", "subject": {"reference": "Patient/" + person},
                "effectiveDateTime": (date(2020, 1, 1) + timedelta(days=day)).isoformat(),
                "medicationCodeableConcept": {"text": exposure["agent"]},
                "dosage": {"dose": {"value": exposure["dose_uM"], "unit": "umol/L"}},
                "note": [{"text": "synthetic cell-line reference; not a patient dose"}]}})
        for lab in observations(person, record["visits"][0]["date"]):
            entry.append({"fullUrl": "urn:uuid:" + lab["id"], "resource": lab})
        entry.append({"fullUrl": "urn:uuid:" + person + "-outcome", "resource": {
            "resourceType": "Observation", "id": person + "-outcome", "status": "preliminary",
            "subject": {"reference": "Patient/" + person}, "effectiveDateTime": record["visits"][-1]["date"],
            "code": {"text": "synthetic outcome"},
            "component": [{"code": {"text": "pCR"}, "valueBoolean": record["outcomes"]["pCR"]},
                          {"code": {"text": "RCB class"}, "valueInteger": record["outcomes"]["RCB_class"]},
                          {"code": {"text": "toxicity grade"}, "valueInteger": record["outcomes"]["toxicity_grade"]}]}})
        for item in entry:
            if "-lab-" in item["resource"].get("id", ""):
                continue
            item["resource"]["meta"] = {"tag": [
                {"system": "urn:onkorag:evidence", "code": "synthetic"},
                {"system": "urn:onkorag:release", "code": "clinical_release_false"},
                {"system": "urn:onkorag:link", "code": "same_patient_false"},
                {"system": "urn:onkorag:training", "code": "eligible_for_training_false"}]}
        bundles.append({"resourceType": "Bundle", "type": "collection", "id": person, "entry": entry})
    write("fhir.ndjson", bundles)
    manifest = {
        "schema": "synthetic-patient-cohort.v1", "clinical_release": False,
        "synthetic_person": True, "same_patient": False, "eligible_for_training": False,
        "patient_data_used": False, "shared_reference_used": True,
        "cellgemma_patient_feature": True, "cellgemma_feature_class": "reference signature projection",
        "records": n, "timeline_rows": len(timeline),
        "rna_shape": list(rna.shape), "fhir_bundles": len(bundles),
        "parameters": PARAMETERS,
        "sources": {"decoder_sha256": hashlib.sha256(DECODER.read_bytes()).hexdigest(),
                    "cellgemma_sha256": hashlib.sha256(CELLGEMMA.read_bytes()).hexdigest(),
                    "cellgemma_signature_sha256": hashlib.sha256(signature.astype("<f4").tobytes()).hexdigest(),
                    "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "outputs": {name: hashlib.sha256((OUT / name).read_bytes()).hexdigest()
                    for name in ("cohort.jsonl", "timeline.jsonl", "fhir.ndjson")},
        "note": "All patients, RNA, exposures and outcomes are synthetic; no real patient data used.",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    verification = {
        "clinical_release": False,
        "unique_ids": len({row["synthetic_person_id"] for row in records}) == n,
        "timeline_rows": len(timeline) == 4 * n,
        "rna_shape": list(rna.shape) == [n, len(genes)],
        "dates_monotonic": all(all(row["visits"][i]["day"] < row["visits"][i + 1]["day"] for i in range(3))
                               for row in records),
        "flags": all(row["synthetic_person"] and not row["same_patient"]
                     and not row["eligible_for_training"] and not row["clinical_release"]
                     for row in records),
        "fhir_bundles": len(bundles) == n,
    }
    (OUT / "verification.json").write_text(json.dumps(verification, indent=2, sort_keys=True) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=1000)
    main(parser.parse_args().n)
