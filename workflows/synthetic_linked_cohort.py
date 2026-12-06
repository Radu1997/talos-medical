"""Build an explicitly synthetic linked cohort from METABRIC, ISPY2, AlphaGenome, Boltz and CellGemma."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import date, timedelta
from pathlib import Path

from onkorag.integrations.synthetic_physics import adjustment, kinetic_burden

ROOT = Path(__file__).resolve().parents[3]
RECOVERY = ROOT / "experiments/composite-molecular-trajectories/source-recovery"
OUT = ROOT / "experiments/synthetic-linked-cohort"
SERIAL = ROOT / "experiments/ispy2-trajectory-interactions/linkage/serial-cohort.json"
BOLTZ = ROOT / "experiments/cellgemma-hf-fold-readout/result.json"
CELLGEMMA = RECOVERY / "cellgemma-paclitaxel-reference.json"
FROZEN = {
    "beta_A": 0.05, "beta_B": 0.5, "beta_M": 0.1,
    "B_bar": 0.5582, "B_bar_source": "observed mean of available linked fold pLDDT values; fixed assumption",
    "shrinking_fraction": 0.8, "decay": 2.0, "growth": 0.2, "horizon": 150.0,
    "pcr_ratio": 0.10, "rcb_bins": [0.10, 0.25, 0.50],
    "toxicity_rule": "grade = min(4, round(total synthetic paclitaxel exposure in uM))",
}
DAYS = (0, 21, 84, 150)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def size(day, baseline, shrinking, decay, growth):
    return kinetic_burden(day, baseline, FROZEN["horizon"], shrinking, decay, growth)


def tag(resource, synthetic=True):
    resource.setdefault("meta", {})["tag"] = [
        {"system": "urn:onkorag:evidence", "code": "synthetic" if synthetic else "research"},
        {"system": "urn:onkorag:release", "code": "clinical_release_false"},
        {"system": "urn:onkorag:link", "code": "same_patient_false"},
        {"system": "urn:onkorag:training", "code": "eligible_for_training_false"},
    ]
    return resource


def main(out_dir=OUT):
    scenarios = [json.loads(line) for line in (RECOVERY / "scenarios-enriched.jsonl").read_text().splitlines() if line]
    serial_payload = json.loads(SERIAL.read_bytes())
    serial = {row["patient"]: row for row in serial_payload["subjects"]}
    boltz = json.loads(BOLTZ.read_bytes())["gene_results"]
    cellgemma = json.loads(CELLGEMMA.read_bytes())
    vehicle = next(row for row in cellgemma["features"] if abs(row["dose_uM"] - 0.5) < 1e-9)
    M = math.sqrt(sum(value * value for value in vehicle["vector"]))
    records, timeline = [], []
    for scenario in scenarios:
        donor = scenario["molecular_parent"]["patient_id"]
        trajectory_id = scenario["trajectory_parent"]["patient"]
        trajectory = serial[trajectory_id]
        baseline = float(trajectory["visits"][0][1])
        scores = scenario["alphagenome"]["scores"]
        A = sum(float(row["quantile_score"]) for row in scores) / len(scores) if scores else None
        genes = sorted({row["gene"] for row in scores})
        folds = []
        for gene in genes:
            if gene in boltz:
                folds.extend(float(fold["complex_plddt"]) for fold in boltz[gene]["folds"])
        B = sum(folds) / len(folds) if folds else None
        molecular_adjustment = adjustment(
            A, B, 0.0, FROZEN["beta_A"], FROZEN["beta_B"], 0.0, FROZEN["B_bar"])
        decay = FROZEN["decay"] * math.exp(molecular_adjustment + FROZEN["beta_M"] * M)
        growth = FROZEN["growth"] * math.exp(-molecular_adjustment)
        synthetic_id = "SYN-" + digest(scenario["scenario_id"])[:12]
        schedule = [{"day": day, "agent": "paclitaxel", "dose": 0.5, "unit": "uM", "synthetic": True}
                    for day in (0, 21, 42)]
        total_dose = sum(row["dose"] for row in schedule)
        record = {
            "synthetic_person_id": synthetic_id, "synthetic_person": True,
            "same_patient": False, "eligible_for_training": False, "clinical_release": False,
            "source_scenario_id": scenario["scenario_id"],
            "trajectory_parent": {**scenario["trajectory_parent"],
                                  "source_path": str(SERIAL.relative_to(ROOT)),
                                  "source_sha256": hashlib.sha256(SERIAL.read_bytes()).hexdigest(),
                                  "usage": "baseline_only; future volumes are synthetic"},
            "molecular_parent": scenario["molecular_parent"],
            "rna": scenario["measured_parent_expression"],
            "pathology": scenario["molecular_parent"]["pathology"],
            "regimen": "paclitaxel-veliparib-carboplatin",
            "exposure_schedule": schedule,
            "regimen_components": [
                {"agent": "paclitaxel", "schedule": "days 0, 21, 42 at 0.5 uM",
                 "basis": "HS-578T reference concentration; synthetic schedule"},
                {"agent": "veliparib", "schedule": "not_modeled", "reason": "no documented concentration or exposure"},
                {"agent": "carboplatin", "schedule": "not_modeled", "reason": "no documented concentration or exposure"},
            ],
            "molecular_features": {
                "A_alphagenome": A, "B_boltz_plddt": B, "M_cellgemma_reference": M,
                "A_available": A is not None, "B_available": B is not None,
                "B_bar": FROZEN["B_bar"], "M_shared": True,
                "coefficient_source": "assumption_only",
                "missing_policy": "null, never zero-filled",
            },
            "kinetics": {"shrinking_fraction": FROZEN["shrinking_fraction"],
                         "decay": decay, "growth": growth, "horizon": FROZEN["horizon"],
                         "formula": "k'=k*exp(bA*A+bB*(B-Bbar)+bM*M); g'=g*exp(-bA*A-bB*(B-Bbar))"},
            "outcomes": {},
        }
        for day in DAYS:
            value = size(day, baseline, FROZEN["shrinking_fraction"], decay, growth)
            timeline.append({
                "synthetic_person_id": synthetic_id, "day": day,
                "date": (date(2020, 1, 1) + timedelta(days=day)).isoformat(),
                "ftv_cm3": value, "ftv_source": "synthetic_from_real_ispy2_baseline",
                "date_source": "synthetic_fixed_schedule", "same_patient": False,
                "synthetic_person": True, "eligible_for_training": False, "clinical_release": False,
            })
        ratio = size(84, baseline, FROZEN["shrinking_fraction"], decay, growth) / baseline
        record["outcomes"] = {
            "pCR": ratio < FROZEN["pcr_ratio"],
            "RCB_class": next((i + 1 for i, cut in enumerate(FROZEN["rcb_bins"]) if ratio < cut), 4),
            "toxicity_grade": min(4, int(round(total_dose))),
            "outcome_source": "deterministic_simulation",
            "outcome_status": "limited_variation",
            "outcome_notes": ["pCR threshold 0.10 is structurally unreachable in this baseline range",
                              "toxicity is constant at grade 2",
                              "RCB variation is one near-threshold record"],
            "toxicity_basis": FROZEN["toxicity_rule"],
        }
        records.append(record)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "cohort.jsonl").write_text("".join(canonical(row) + "\n" for row in records), encoding="utf-8")
    (out_dir / "timeline.jsonl").write_text("".join(canonical(row) + "\n" for row in timeline), encoding="utf-8")
    by_person = {row["synthetic_person_id"]: [] for row in records}
    for row in timeline:
        by_person[row["synthetic_person_id"]].append(row)
    bundles = []
    for record in records:
        person = record["synthetic_person_id"]
        visits = sorted(by_person[person], key=lambda row: row["day"])
        entry = [
            {"resource": tag({"resourceType": "Patient", "id": person,
                              "identifier": [{"system": "urn:onkorag:synthetic", "value": person}]})},
            {"resource": tag({"resourceType": "ResearchStudy", "id": "synthetic-linked",
                              "title": "OnkoRAG synthetic linked cohort", "status": "completed"})},
            {"resource": tag({"resourceType": "ResearchSubject", "id": person + "-subject",
                              "individual": {"reference": "Patient/" + person},
                              "study": {"reference": "ResearchStudy/synthetic-linked"}})},
            {"resource": tag({"resourceType": "Specimen", "id": person + "-rna",
                              "subject": {"reference": "Patient/" + person},
                              "collection": {"collectedDateTime": visits[0]["date"]},
                              "note": [{"text": "synthetic link; RNA donor " + record["molecular_parent"]["patient_id"]}]})},
            {"resource": tag({"resourceType": "MolecularSequence", "id": person + "-rna-seq",
                              "subject": {"reference": "Patient/" + person},
                              "specimen": {"reference": "Specimen/" + person + "-rna"},
                              "type": "rna", "coordinateSystem": 0,
                              "note": [{"text": "RNA source " + record["rna"]["source"] + " sha256=" + record["rna"]["sha256"]}]})},
        ]
        for visit in visits:
            entry.append({"resource": tag({"resourceType": "Observation", "id": person + "-ftv-" + str(visit["day"]),
                                           "status": "final", "subject": {"reference": "Patient/" + person},
                                           "effectiveDateTime": visit["date"], "code": {"text": "synthetic FTV"},
                                           "valueQuantity": {"value": visit["ftv_cm3"], "unit": "cm3"}})})
        for exposure in record["exposure_schedule"]:
            day = exposure["day"]
            entry.append({"resource": tag({"resourceType": "MedicationAdministration",
                                           "id": person + "-med-" + str(day), "status": "completed",
                                           "subject": {"reference": "Patient/" + person},
                                           "effectiveDateTime": (date(2020, 1, 1) + timedelta(days=day)).isoformat(),
                                           "medicationCodeableConcept": {"text": exposure["agent"]},
                                           "dosage": {"dose": {"value": exposure["dose"], "unit": "umol/L"}},
                                           "note": [{"text": "synthetic cell-line reference concentration; not a patient dose; veliparib/carboplatin not modeled"}]})})
        entry.append({"resource": tag({"resourceType": "Observation", "id": person + "-outcome",
                                       "status": "final", "subject": {"reference": "Patient/" + person},
                                       "status": "preliminary", "effectiveDateTime": visits[-1]["date"],
                                       "code": {"text": "synthetic outcome"},
                                       "component": [
                                           {"code": {"text": "pCR"}, "valueBoolean": record["outcomes"]["pCR"]},
                                           {"code": {"text": "RCB class"}, "valueInteger": record["outcomes"]["RCB_class"]},
                                           {"code": {"text": "toxicity grade"}, "valueInteger": record["outcomes"]["toxicity_grade"]}]})})
        for item in entry:
            item["fullUrl"] = "urn:uuid:" + item["resource"]["id"]
        bundles.append({"resourceType": "Bundle", "type": "collection", "id": person,
                        "entry": entry, "meta": {"tag": [
                            {"system": "urn:onkorag:evidence", "code": "synthetic"},
                            {"system": "urn:onkorag:release", "code": "clinical_release_false"},
                            {"system": "urn:onkorag:link", "code": "same_patient_false"},
                            {"system": "urn:onkorag:training", "code": "eligible_for_training_false"}]}})
    (out_dir / "fhir.ndjson").write_text("".join(canonical(row) + "\n" for row in bundles), encoding="utf-8")
    paths = {"cohort": out_dir / "cohort.jsonl", "timeline": out_dir / "timeline.jsonl", "fhir": out_dir / "fhir.ndjson"}
    manifest = {
        "clinical_release": False, "synthetic_person": True, "same_patient": False,
        "eligible_for_training": False, "records": len(records), "timeline_rows": len(timeline),
        "fhir_bundles": len(bundles),
        "rna_donors": len({row["molecular_parent"]["patient_id"] for row in records}),
        "trajectory_parents": len({row["trajectory_parent"]["patient"] for row in records}),
        "A_available": sum(row["molecular_features"]["A_available"] for row in records),
        "B_available": sum(row["molecular_features"]["B_available"] for row in records),
        "sources": {"scenarios_sha256": hashlib.sha256((RECOVERY / "scenarios-enriched.jsonl").read_bytes()).hexdigest(),
                    "serial_sha256": hashlib.sha256(SERIAL.read_bytes()).hexdigest(),
                    "boltz_sha256": hashlib.sha256(BOLTZ.read_bytes()).hexdigest(),
                    "cellgemma_sha256": hashlib.sha256(CELLGEMMA.read_bytes()).hexdigest(),
                    "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        "outputs": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in paths.items()},
        "coefficients": FROZEN,
        "note": "Synthetic persons link real donor RNA to real trajectory baselines; source identities are not the same person.",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    verification = {
        "clinical_release": False,
        "unique_synthetic_ids": len({row["synthetic_person_id"] for row in records}) == len(records),
        "timeline_links_valid": all(any(t["synthetic_person_id"] == row["synthetic_person_id"] for t in timeline) for row in records),
        "dates_monotonic": all(
            all(left["day"] < right["day"] for left, right in zip(rows, rows[1:]))
            for rows in [[row for row in timeline if row["synthetic_person_id"] == person]
                         for person in {row["synthetic_person_id"] for row in timeline}]),
        "same_patient_false": all(row["same_patient"] is False for row in records),
        "synthetic_person_true": all(row["synthetic_person"] is True for row in records),
        "eligible_for_training_false": all(row["eligible_for_training"] is False for row in records),
        "fhir_references_resolved": all(
            all((reference.split("/", 1)[1] in {entry["resource"].get("id") for entry in bundle["entry"]})
                for entry in bundle["entry"] for reference in _references(entry["resource"]))
            for bundle in bundles),
        "outputs": manifest["outputs"],
    }
    (out_dir / "verification.json").write_text(json.dumps(verification, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))


def _references(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "reference" and isinstance(item, str) and "/" in item:
                yield item
            else:
                yield from _references(item)
    elif isinstance(value, list):
        for item in value:
            yield from _references(item)


if __name__ == "__main__":
    main()
