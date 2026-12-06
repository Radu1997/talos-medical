"""Semi-synthetic FHIR cases from observed public-corpus clinical combinations.

Donors are sampled without replacement and partitioned BEFORE generation. Clinical
relationships are preserved; identities and dates are new. This is not anonymous
synthetic data: rare clinical combinations can still resemble their public donors.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from onkorag.core.domain import PatientCase, canon_label
from onkorag.fhir.parser import parse_bundle
from onkorag.fhir.profiles import LOINC, MTB, ONKO


def _cc(system, code):
    return {"coding": [{"system": system, "code": str(code)}]}


def make_bundle(case: PatientCase, pid: str, rng: random.Random) -> dict:
    """Serialize only model-supported clinical fields; no copied source identifiers/text."""
    dx = date(2024, 1, 1) + timedelta(days=rng.randrange(365))
    patient = {"resourceType": "Patient", "id": pid}
    if case.age_at_dx is not None:
        age = max(18, min(100, case.age_at_dx + rng.randint(-2, 2)))
        patient["birthDate"] = dx.replace(year=dx.year - age).isoformat() if not (
            dx.month == 2 and dx.day == 29) else date(dx.year - age, 2, 28).isoformat()
    resources = [patient, {
        "resourceType": "Condition", "meta": {"profile": [ONKO + "mii-pr-onko-diagnose-primaertumor"]},
        "code": _cc("http://hl7.org/fhir/sid/icd-10", case.icd10), "onsetDateTime": dx.isoformat(),
    }]

    def obs(profile, code, **values):
        resources.append({"resourceType": "Observation", "status": "final",
                          "meta": {"profile": [profile]}, "code": _cc("http://loinc.org", code), **values})

    components = [{"code": _cc("http://loinc.org", LOINC["c" + axis.upper()]),
                   "valueCodeableConcept": _cc("urn:tnm", getattr(case, axis))}
                  for axis in ("t", "n", "m") if getattr(case, axis)]
    if components or case.uicc_stage:
        values = {"component": components}
        if case.uicc_stage:
            values["valueCodeableConcept"] = _cc("urn:uicc", case.uicc_stage)
        obs(ONKO + "mii-pr-onko-tnm-klassifikation", "21908-9", **values)
    for value, profile, code, system in (
        (case.grading, "mii-pr-onko-grading", "33732-9", "urn:grading"),
        (case.icdo3_morphology, "mii-pr-onko-histologie-icdo3", "59847-4", "urn:oid:2.16.840.1.113883.6.43.1"),
    ):
        if value:
            obs(ONKO + profile, code, valueCodeableConcept=_cc(system, value))
    for key, value in case.biomarkers.items():
        obs(MTB + "mii-pr-mtb-molekularer-biomarker", key, valueString=value)
        resources[-1]["code"] = _cc("urn:onkorag:biomarker", key)
    for variant in case.variants:
        comps = []
        for key, value in asdict(variant).items():
            if value is None:
                continue
            loinc = LOINC["start" if key == "pos" else key]
            comps.append({"code": _cc("http://loinc.org", loinc), "valueString": str(value)})
        obs(MTB + "mii-pr-mtb-variante", LOINC["variant"], component=comps)
    for code in case.prior_therapies:
        suffix = {"OP": "operation", "ST": "strahlentherapie"}.get(code, "systemische-therapie")
        resources.append({"resourceType": "Procedure", "status": "completed",
                          "meta": {"profile": [ONKO + "mii-pr-onko-" + suffix]},
                          "code": _cc("urn:onkorag:obds-therapieart", code),
                          "performedDateTime": (dx - timedelta(days=30)).isoformat()})
    full_urls = [f"urn:uuid:{uuid5(NAMESPACE_URL, pid + ':' + str(i))}" for i in range(len(resources))]
    for i, resource in enumerate(resources):
        resource.setdefault("id", f"{pid}-r{i}")
        if resource["resourceType"] != "Patient":
            resource["subject"] = {"reference": full_urls[0]}
    return {"resourceType": "Bundle", "id": pid, "type": "collection",
            "meta": {"tag": [{"system": "urn:onkorag:data-kind", "code": "semi-synthetic"}]},
            "entry": [{"fullUrl": full_urls[i],
                       "resource": r} for i, r in enumerate(resources)]}


def generate(corpus_dir, out_dir, n=400, seed=42):
    if n < 12:
        raise ValueError("At least 12 cases are required for train/calibration/test partitions")
    corpus, out = Path(corpus_dir), Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise ValueError("Synthetic output directory must be empty (use a new directory)")
    rows = [json.loads(line) for line in (corpus / "index.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    eligible = {r["id"]: r for r in rows if r.get("label_quality") == "explicit"
                and r.get("label") and r.get("entity") not in (None, "UNK")}
    if n > len(eligible):
        raise ValueError(f"Requested {n} distinct donors, only {len(eligible)} eligible")
    rng = random.Random(seed)
    donors = sorted(eligible.values(), key=lambda r: r["id"])
    rng.shuffle(donors)
    selected = donors[:n]
    a, b = int(n * .5), int(n * .75)
    records = []
    # Read all selected donors first so missing/corrupt source files fail before writing.
    for i, row in enumerate(selected):
        sid = row["id"]
        source = (corpus / "bundles" / f"{sid}.json").resolve()
        if not source.is_relative_to((corpus / "bundles").resolve()):
            raise ValueError("Unsafe source identifier")
        case = parse_bundle(json.loads(source.read_text(encoding="utf-8")), "donor",
                            index_date=date.fromisoformat(row["index_date"]))
        if not case.icd10:
            raise ValueError(f"Indexed diagnosis missing from source bundle {sid}")
        pid = f"synthetic-{seed}-{i:04d}"
        split = "train" if i < a else "calibration" if i < b else "test"
        bundle = make_bundle(case, pid, rng)
        records.append((bundle, {"id": pid, "split": split, "entity": case.entity,
                                  "source_id": sid, "source_project": row.get("project"),
                                  "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                                  "label": row["label"], "label_quality": "explicit",
                                  "label_source": row.get("label_source", "received treatment proxy"),
                                  "path": f"{split}/{pid}.json"}))
    out.mkdir(parents=True, exist_ok=True)
    for bundle, row in records:
        path = out / row["path"]
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(bundle, indent=2, allow_nan=False), encoding="utf-8")
        row["bundle_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = {"schema_version": 1, "seed": seed, "n": n,
                "method": "distinct clinical templates; synthetic IDs/dates; age jitter +/-2 years",
                "limitations": ["Received-treatment labels are proxies, not MTB recommendations or optimal therapies.",
                                "Clinical combinations remain corpus-derived; this is not an anonymity guarantee.",
                                "No invented comorbidities; donor missingness is retained.",
                                "No synthetic slide pixels, protein sequences or protein abundances."],
                "by_entity": dict(Counter(r["entity"] for _, r in records)),
                "split_counts": dict(Counter(r["split"] for _, r in records)),
                "records": [r for _, r in records]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {k: v for k, v in manifest.items() if k != "records"}


def load_dataset(directory):
    root = Path(directory).resolve()
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    seen, source_splits = set(), {}
    splits = {key: [] for key in ("train", "calibration", "test")}
    for row in manifest["records"]:
        if not re.fullmatch(r"synthetic--?\d+-\d+", row["id"]):
            raise ValueError("Invalid synthetic case ID")
        if row["label"] == "NONE" or canon_label(row["label"].split("+")) != row["label"]:
            raise ValueError("Invalid treatment label")
        if row["id"] in seen or row["split"] not in splits:
            raise ValueError("Duplicate ID or invalid split in manifest")
        seen.add(row["id"])
        if row["source_id"] in source_splits:
            raise ValueError("Repeated source donor in dataset; calibration units must be distinct")
        source_splits[row["source_id"]] = row["split"]
        path = (root / row["path"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Bundle path escapes dataset directory")
        if row.get("bundle_sha256") and hashlib.sha256(path.read_bytes()).hexdigest() != row["bundle_sha256"]:
            raise ValueError("Generated bundle checksum does not match manifest")
        bundle = json.loads(path.read_text(encoding="utf-8"))
        splits[row["split"]].append((row, bundle))
    if any(not values for values in splits.values()):
        raise ValueError("Dataset must have nonempty train, calibration and test splits")
    return manifest, splits
