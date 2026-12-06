"""Transfer a source-fitted clinical response baseline between two public GEO cohorts."""
from collections import Counter
import csv
import gzip
import json
import math
from pathlib import Path
import re

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from onkorag.core.artifacts import file_sha256
from onkorag.research.atomic_io import write_json


SOURCE, TARGET = "GSE240671", "GSE32646"
FEATURES = ["age_years", "histologic_grade_1_to_3"]
RCB = {"no residual disease": 1, "minimal residual disease": 0,
       "moderate residual disease": 0, "extensive residual disease": 0}
PUBLICATIONS = {SOURCE: "https://doi.org/10.1002/1878-0261.13813",
                TARGET: "https://doi.org/10.1111/j.1349-7006.2012.02231.x"}


def pilot_inputs(geo_dir):
    return [Path(geo_dir) / series / "matrix.txt.gz" for series in (SOURCE, TARGET)]


def _read_metadata(path, series):
    """GEO can shift fields across columns. Parse the key inside each individual cell."""
    header = {}
    characteristics = []
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        for line in csv.reader(stream, delimiter="\t"):
            if not line:
                continue
            key, *values = line
            if key == "!series_matrix_table_begin":
                break
            if key == "!Sample_characteristics_ch1":
                characteristics.append(values)
            elif key in ("!Series_geo_accession", "!Sample_geo_accession", "!Sample_title", "!Series_summary"):
                if key in header:
                    raise ValueError(f"Repeated GEO field {key}")
                header[key] = values
        else:
            raise ValueError("Missing GEO series matrix boundary")
    if header["!Series_geo_accession"] != [series]:
        raise ValueError(f"Expected GEO series {series}")
    samples, titles = header["!Sample_geo_accession"], header["!Sample_title"]
    if (not samples or len(set(samples)) != len(samples) or
            not all(re.fullmatch(r"GSM\d+", item) for item in samples)):
        raise ValueError("Invalid or repeated GEO specimen accession")
    if any(len(row) != len(samples) for row in [titles, *characteristics]):
        raise ValueError("Misaligned GEO sample metadata")
    if series == TARGET and "p-fec" not in header["!Series_summary"][0].lower():
        raise ValueError("Expected the recorded P-FEC protocol in target series metadata")
    records = [{"sample": sample, "title": title} for sample, title in zip(samples, titles)]
    for fields in characteristics:
        for record, cell in zip(records, fields):
            name, sep, value = cell.partition(":")
            if sep:
                name = name.strip().lower()
                if name in record:
                    raise ValueError(f"Repeated characteristic {name} for {record['sample']}")
                record[name] = value.strip().lower()
    return records


def _eligible(rows, series):
    eligible, exclusions, donors = [], Counter(), set()
    for row in rows:
        if series == SOURCE:
            if row.get("timing biopsies") != "pre-surgery" or "pre-treatment" not in row["title"].lower():
                exclusions["not_a_pretreatment_biopsy"] += 1
                continue
            donor = row.get("patient id")
        else:
            match = re.fullmatch(r"Breast cancer tumor (OU-\d+)", row["title"], re.IGNORECASE)
            donor = match[1].lower() if match else None
        if not donor or donor in donors:
            raise ValueError("Missing or repeated baseline donor within series")
        donors.add(donor)
        if series == SOURCE:
            if (row.get("nac category") != "anthracyclines and taxanes"
                    or row.get("nac herceptin_binary") != "no"):
                exclusions["outside_recorded_regimen"] += 1
                continue
            label = RCB.get(row.get("rcb category"))
            age, grade = row.get("age diagnostic"), row.get("grade")
        else:
            label = {"pcr": 1, "ncr": 0}.get(row.get("pathologic response pcr ncr"))
            age, grade = row.get("age"), row.get("histological grade")
        if label is None:
            exclusions["unmapped_pathology_label"] += 1
            continue
        try:
            age = float(age)
        except (ValueError, TypeError):
            age = math.nan
        if not 18 <= age <= 120 or grade not in ("1", "2", "3"):
            exclusions["missing_or_invalid_baseline_feature"] += 1
            continue
        eligible.append({"sample": row["sample"], "donor": donor, "x": [age, int(grade)], "y": label})
    if not eligible:
        raise ValueError(f"No eligible patients in {series}")
    return eligible, dict(sorted(exclusions.items()))


def _fit_source(rows, digest):
    x = [r["x"] for r in rows]
    y = [r["y"] for r in rows]
    if len(set(y)) != 2:
        raise ValueError("Both source response classes are required")
    scale = StandardScaler().fit(x)
    model = LogisticRegression(C=1.0, solver="lbfgs", max_iter=500).fit(scale.transform(x), y)
    return {"schema": "geo-response-checkpoint.v1", "source": SOURCE, "source_sha256": digest,
            "features": FEATURES, "source_n": len(rows), "source_prevalence": float(np.mean(y)),
            "mean": scale.mean_.tolist(), "scale": scale.scale_.tolist(),
            "weights": model.coef_[0].tolist(), "intercept": float(model.intercept_[0]),
            "fit": "L2 logistic regression, C=1, with source-only feature standardization"}


def _score(rows, checkpoint):
    x = np.asarray([r["x"] for r in rows])
    standardized = (x - checkpoint["mean"]) / checkpoint["scale"]
    prob = expit(standardized @ checkpoint["weights"] + checkpoint["intercept"])
    truth = np.asarray([r["y"] for r in rows])
    prevalence = checkpoint["source_prevalence"]
    squared_errors = np.square(prob - truth)
    baseline_errors = np.square(prevalence - truth)
    paired_gain = baseline_errors - squared_errors
    rng = np.random.default_rng(20261202)
    # One row per donor. Resample paired differences using a fixed seed.
    bootstrap = rng.choice(paired_gain, size=(2000, len(rows)), replace=True).mean(axis=1)
    metrics = {"auc": float(roc_auc_score(truth, prob)) if len(set(truth)) > 1 else None,
               "brier": float(np.mean(squared_errors)),
               "source_prevalence_brier": float(np.mean(baseline_errors)),
               "brier_gain_over_prevalence": float(np.mean(paired_gain)),
               "brier_gain_patient_bootstrap_95ci": np.quantile(bootstrap, [0.025, 0.975]).tolist(),
               "bootstrap_replicates": 2000, "bootstrap_seed": 20261202}
    predictions = [{"sample": r["sample"], "patient": r["donor"], "probability_pcr": float(p),
                    "observed_pcr": r["y"]} for r, p in zip(rows, prob)]
    return metrics, predictions


def run_pilot(geo_dir, output_dir):
    """Write a frozen-model engineering control inside the caller's publication stage."""
    source_path, target_path = pilot_inputs(geo_dir)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    source_digest = file_sha256(source_path)
    source_raw = _read_metadata(source_path, SOURCE)
    source, source_exclusions = _eligible(source_raw, SOURCE)
    if file_sha256(source_path) != source_digest:
        raise OSError("GEO source changed during training input load")
    checkpoint_path = out / "checkpoint.json"
    write_json(checkpoint_path, _fit_source(source, source_digest))
    frozen = json.loads(checkpoint_path.read_bytes())
    target_digest = file_sha256(target_path)
    target_raw = _read_metadata(target_path, TARGET)
    target, target_exclusions = _eligible(target_raw, TARGET)
    if file_sha256(target_path) != target_digest:
        raise OSError("GEO target changed during evaluation input load")
    if {r["sample"] for r in source_raw} & {r["sample"] for r in target_raw}:
        raise ValueError("Source and validation series overlap by sample accession")
    metrics, predictions = _score(target, frozen)
    prediction_path = out / "validation-predictions.json"
    write_json(prediction_path, predictions)
    return {
        "schema": "geo-response-transfer.v1", "status": "evaluated", "task": "response_only_control",
        "features": FEATURES, "source_count": len(source), "validation_count": len(target),
        "source_positives": sum(r["y"] for r in source), "validation_positives": sum(r["y"] for r in target),
        "source": SOURCE, "validation": TARGET, "publications": PUBLICATIONS, "target_fitting": False,
        "source_endpoint": "RCB no residual disease versus any residual disease",
        "validation_endpoint": "pCR versus nCR; absence of residual invasive cancer in breast and axilla",
        "source_regimen": "Recorded anthracyclines and taxanes without neoadjuvant trastuzumab",
        "validation_regimen": "Series protocol of paclitaxel followed by FEC",
        "input_sha256": {SOURCE: source_digest, TARGET: target_digest},
        "sample_counts": {SOURCE: len(source_raw), TARGET: len(target_raw)},
        "exclusions": {SOURCE: source_exclusions, TARGET: target_exclusions},
        "metrics": metrics,
        "files": {p.name: file_sha256(p) for p in (checkpoint_path, prediction_path)},
        "limitations": [
            "Clinical covariates predict a recorded response under a regimen family. Drug schedules can differ.",
            "Each eligible donor contributes one baseline sample. Belgian and Japanese studies have different "
            "recruitment sites and disjoint GEO sample IDs. A global donor linkage key is unavailable.",
            "The target has been used in prior workspace analyses. This is a fixed protocol replay.",
            "These matrices lack comparable timed serial burden and outcomes under alternative plans. "
            "This evaluation cannot identify tumor physics, comparative benefit, toxicity, or an optimal care plan.",
        ],
    }
