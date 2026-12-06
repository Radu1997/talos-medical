"""Reconcile parallel longitudinal trial models and the cBioPortal molecular workflow."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import math
from pathlib import Path
import re
import sys
from importlib.metadata import version
from xml.etree import ElementTree

from onkorag.research.atomic_io import write_json
from onkorag.workflows import cellgamma_trajectory, cellgemma_trajectory, cohort_bridge, trajectory_masks, trajectory_molecular, trajectory_timeline, tumor_trajectories
from onkorag.workflows.bridge_store import Store, read_json, json_digest


def clinical_table(path):
    import pyarrow.parquet as pq
    return pq.read_table(path).to_pylist()


def ffcd_cohort(path):
    """Undo the released Box-Cox transform for quantifiable measurements in FFCD 2000-05."""
    subjects = {}
    censored = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            patient = row["id"]
            arm = {"S": "Sequential chemotherapy", "C": "Combination chemotherapy"}[row["treatment"]]
            subject = subjects.setdefault(patient, {"patient": patient, "arm": arm, "visits": []})
            if subject["arm"] != arm:
                raise ValueError("FFCD participant has conflicting randomized strategies")
            transformed = float(row["tumor.size"])
            if transformed <= -3.33:
                censored += 1
                continue
            size = (1 + 0.3 * transformed) ** (1 / 0.3)
            subject["visits"].append((float(row["year"]), size))
    return {"study": "FFCD 2000-05", "disease": "colorectal", "clock": "years from trial baseline",
            "measurement": "sum of target-lesion longest diameters", "unit": "FFCD source length units",
            "knots": [0, 0.125, 0.25, 0.5, 0.75, 1], "subjects": list(subjects.values()),
            "left_censored_measurements_excluded": censored,
            "source_ref": "https://cran.r-universe.dev/frailtypack/data/colorectalLongi/csv"}


def trial_series(data, extra, out):
    subjects = []
    for r in clinical_table(data / "v25/ispy1_clinical/000000000000.parquet"):
        visits = [(t, float(r[k])) for t, k in enumerate(
            ("mri_ld_baseline", "mri_ld_1_3dac", "mri_ld_interreg", "mri_ld_presurg")) if r[k] not in ("", None, "NA")]
        subjects.append({"patient":r["dicom_patient_id"], "arm":"AC-based neoadjuvant trial cohort", "visits":visits})
    cohorts = [{"study":"I-SPY1", "disease":"breast", "clock":"protocol_visit_index", "measurement":"MRI longest diameter",
                "unit":"source diameter units", "knots":[0,1,2,3], "subjects":subjects},
               ffcd_cohort(data/"FFCD-longitudinal.csv")]
    for path in sorted(extra.glob("*.json")):
        cohort = read_json(path)
        if cohort.get("evidence_class") != "measured" or not cohort.get("source_ref"):
            raise ValueError(f"Expected measured study with source_ref in {path.name}")
        cohorts.append(cohort)
    reports = []
    for i, cohort in enumerate(cohorts):
        study = cohort["study"]
        if any(s["study"] == study for s in reports):
            raise ValueError("Duplicate trajectory study")
        report, predictions = tumor_trajectories.fit_series(cohort["subjects"], **{
            k:cohort[k] for k in ("study","clock","measurement","unit","knots")})
        report["series_file"] = f"series-{i}.json"
        report["disease"] = cohort.get("disease")
        report["source_ref"] = cohort.get("source_ref", "https://www.cancerimagingarchive.net/collection/ispy1/")
        if "left_censored_measurements_excluded" in cohort:
            report["left_censored_measurements_excluded"] = cohort["left_censored_measurements_excluded"]
        write_json(out/report["series_file"], predictions)
        reports.append(report)
    # ACRIN 6698 participants can also appear in I-SPY 2. Count the trial participant once.
    ispy2 = clinical_table(data/"v25/ispy2_clinical/000000000000.parquet")
    acrin = clinical_table(data/"v25/acrin_6698_clinical/000000000000.parquet")
    baseline = {}
    for r in acrin:
        if r["mrld"] not in ("NA", "", None):
            patient = str(r["i_spy_2_research_id"])
            value = float(r["mrld"])
            if patient in baseline and baseline[patient] != value:
                raise ValueError("Conflicting ACRIN baseline measurements")
            baseline[patient] = value
    arms, seen = defaultdict(list), set()
    for r in ispy2:
        patient = str(r["patient_id"])
        if patient in seen:
            raise ValueError("Repeated I-SPY 2 participant")
        seen.add(patient)
        if r["pcr"] in (0, 1):
            arms[r["arm"]].append((r["pcr"], baseline.get(patient)))
    response = {arm:{"patients":len(values),"pathologic_complete_responses":sum(v for v,_ in values),
                      "with_acrin_baseline_diameter":sum(d is not None for _,d in values)}
                for arm,values in sorted(arms.items())}
    write_json(out/"ispy2-recorded-response.json", response)
    return {"studies":reports, "ISPY2_response_patients":sum(x["patients"] for x in response.values()),
            "ISPY2_recorded_arms":len(arms), "ISPY2_ACRIN_baseline_matches":sum(
                x["with_acrin_baseline_diameter"] for x in response.values())}


def paclitaxel_neuropathy(path):
    """Extract the assessed denominator and observed grade counts at each administration."""
    root = ElementTree.parse(path)
    if "PMC11458724" not in {e.text for e in root.iter("article-id")}:
        raise ValueError("Unexpected neurotoxicity publication")
    table = root.find(".//table-wrap[@id='Tab2']")
    rows = [["".join(cell.itertext()).strip() for cell in row] for row in table.iter("tr")]
    if (len(rows) != 5 or len(rows[0]) != 13 or len(rows[1]) != 12
            or [r[0].split()[0] for r in rows[2:]] != ["G0", "G1", "G2"]):
        raise ValueError("Unexpected neuropathy grading table")
    points = []
    for i, n in enumerate(rows[1], start=1):
        assessed = int(re.fullmatch(r"\(No\. (\d+)\)", n)[1])
        grades = [int(row[i].split()[0]) for row in rows[2:]]
        if sum(grades) != assessed:
            raise ValueError("Observed CTCAE grades differ from the assessed denominator")
        points.append({"administration": i, "assessed": assessed, "G0": grades[0], "G1": grades[1],
                       "G2": grades[2], "grade_2_prevalence": grades[2] / assessed,
                       "any_grade_prevalence": (grades[1] + grades[2]) / assessed})
    return {"study": "Early taxane exposure and neurotoxicity in breast cancer patients",
            "exposure": "weekly paclitaxel", "endpoint": "peripheral neuropathy grade at assessment",
            "clock": "administration index", "estimate": "prevalence among assessed participants",
            "source_ref": "https://doi.org/10.1007/s00520-024-08908-2", "table": "2", "series": points}


def safety(data, extra, out):
    trial = read_json(data / "NCT00861705-AE.json")
    arms = [{"arm": g["title"], "affected":g["seriousNumAffected"], "at_risk":g["seriousNumAtRisk"],
             "observed_fraction":g["seriousNumAffected"]/g["seriousNumAtRisk"]} for g in trial["eventGroups"]]
    curves = []
    neuropathy = paclitaxel_neuropathy(data/"PMC11458724-eutils.ncbi.nlm.nih.gov.xml")
    write_json(out/"paclitaxel-neuropathy.json", neuropathy)
    for path in sorted(extra.glob("*.json")):
        study = read_json(path)
        if study.get("evidence_class") != "measured" or not all(study.get(k) for k in ("study","endpoint","time_origin","source_ref")):
            raise ValueError("Toxicity data require a measured first-event endpoint, origin and source")
        groups = defaultdict(list)
        for r in study["subjects"]:
            groups[r["arm"]].append(r)
        for arm, rows in groups.items():
            curves.append({"study":study["study"], "arm":arm, "endpoint":study["endpoint"],
                           "time_origin":study["time_origin"], "source_ref":study["source_ref"],
                           "curve":tumor_trajectories.event_curve(rows)})
    write_json(out/"event-curves.json", curves)
    return {"trial":"NCT00861705", "endpoint":"participants with at least one serious adverse event",
            "time_frame":trial.get("timeFrame"), "arms":arms, "timed_curves":len(curves),
            "observed_neuropathy_assessments":len(neuropathy["series"]),
            "prevalence_file":"paclitaxel-neuropathy.json",
            "time_status":"observed event and censor times" if curves else "awaiting observed event and censor times"}


class TrajectoryHarness(cohort_bridge.Harness):
    def __init__(self, state):
        self.store = Store(state)
        self.runtime = {p:version(p) for p in ("numpy","pyarrow","scipy","scikit-learn")}
        self.runtime["python"] = sys.version.split()[0]
        self.code = {}
        package = Path(__file__).parent
        for stage, names in {"projection":["tumor_trajectories.py"],"trajectory":["tumor_trajectories.py"], "toxicity":["tumor_trajectories.py"],
                             "imaging":["trajectory_masks.py"], "imaging_timeline":["trajectory_timeline.py","trajectory_masks.py","tumor_trajectories.py"],
                             "cellgamma_forecast":["cellgamma_trajectory.py","clinical_forecast.py","cellgamma_adapter.py","tumor_trajectories.py"],
                             "cellgemma_forecast":["cellgemma_trajectory.py","cellgemma_evidence.py","cellgemma_reference.py",
                                                  "cellgemma_decoder_numpy.py","cellgemma_feature.py","tumor_trajectories.py"],
                             "molecular":["trajectory_molecular.py","cellgemma_replay.py",
                                          "../research/reconstruction_evidence.py","../imaging/fold_features.py"]}.items():
            self.code[stage] = json_digest([self.store.digest(p) for p in [Path(__file__), *(package/n for n in names)]])

    def process(self, job):
        spec = read_json(job)
        if spec["schema"] != "trajectory-study.v1":
            raise ValueError("Expected trajectory-study.v1")
        paths = {k:cohort_bridge.resolve(job.parent,v) for k,v in spec.items() if k != "schema"}
        data, report = paths["data"], paths["molecular_report"]
        extra, toxicity, cells, snapshot = (paths[k] for k in ("cohorts", "toxicity", "conditions", "snapshot"))
        def inputs(stage):
            if stage == "imaging":
                return trajectory_masks.files(paths["pilot_masks"])
            if stage == "trajectory":
                return [*(data/f"v25/{table}/000000000000.parquet" for table in
                          ("ispy1_clinical","ispy2_clinical","acrin_6698_clinical")),
                        data/"FFCD-longitudinal.csv", *sorted(extra.glob("*.json"))]
            if stage == "toxicity":
                return [data/"NCT00861705-AE.json", data/"PMC11458724-eutils.ncbi.nlm.nih.gov.xml",
                        *sorted(toxicity.glob("*.json"))]
            return [report, report.parent/"variants.json", report.parent/"predictions.jsonl", paths["fold"],
                    data/"PIK3CA-alphafold.json", data/"AF-P42336-F1-model_v6.pdb", *sorted(cells.glob("*.json")),
                    *sorted(p for p in snapshot.rglob("*") if p.is_file())]
        def run(name, producer):
            def signature():
                return {str(p):self.store.digest(p) for p in inputs(name)}
            try:
                before = signature()
                def produce(folder):
                    value = producer(folder)
                    if before != signature():
                        raise OSError("Branch inputs changed during processing")
                    return value
                return self.stage(name, {"inputs":before}, produce), None
            except Exception as exc:
                return None, f"{type(exc).__name__}: {exc}"
        producers = {"trajectory":lambda out: trial_series(data,extra,out), "toxicity":lambda out:safety(data,toxicity,out),
                     "molecular":lambda out:trajectory_molecular.map_structures(report,paths["fold"],data/"PIK3CA-alphafold.json",
                            data/"AF-P42336-F1-model_v6.pdb",cells,snapshot,out)}
        if "pilot_masks" in paths:
            producers["imaging"]=lambda out:trajectory_masks.publish(paths["pilot_masks"],out,self.store.digest)
        with ThreadPoolExecutor(max_workers=len(producers)) as pool:
            futures = {k:pool.submit(run,k,p) for k,p in producers.items()}
            results = {k:f.result() for k,f in futures.items()}
        stages = {k:str(a.directory) for k,(a,_) in results.items() if a}
        errors = {k:e for k,(_,e) in results.items() if e}
        if "trajectory" in stages and "molecular" in stages:
            trial, molecular = results["trajectory"][0], results["molecular"][0]
            def contexts():
                return [read_json(p) for p in sorted(paths["baseline_contexts"].glob("*.json"))]
            deposits = contexts()
            def project_cases(out):
                samples = {(r["study"],r["patient"],r["sample"]) for r in read_json(molecular.directory/"specimen-structures.json")}
                models = {r["study"]:r for r in trial.result["studies"]}
                projections = []
                matched = set()
                for r in deposits:
                    case = tuple(r[k] for k in ("study","patient","sample"))
                    if case not in samples or not r["source_ref"] or r["baseline_known_pretherapy"] is not True:
                        raise ValueError("Unverified specimen baseline context")
                    model = models[r["training_study"]]
                    if model["disease"] != molecular.result["disease"]:
                        raise ValueError("Training disease differs from the specimen cohort")
                    if (model["measurement"],model["unit"]) != (r["measurement"],r["unit"]):
                        raise ValueError("Incompatible baseline units or measurement")
                    if type(r["baseline"]) not in (int,float) or not math.isfinite(r["baseline"]) or r["baseline"] <= 0:
                        raise ValueError("Expected finite positive measured baseline")
                    series = tumor_trajectories.project(model,r["arm"],r["baseline"])
                    projections.append({**r,"clock":model["clock"],"modeled_series":series})
                    if series:
                        matched.add(case)
                write_json(out/"projected-cases.json",projections)
                return {"eligible_molecular_specimens":len(samples),"with_supported_serial_projection":len(matched),
                        "submitted_baselines":len(deposits),"scope":"trial response law applied to matched pretherapy baseline"}
            artifact = self.stage("projection",{"trajectory":trial.key,"molecular":molecular.key,"contexts":deposits},project_cases)
            if deposits != contexts():
                raise OSError("Specimen baseline changed during projection")
            stages["projection"] = str(artifact.directory)
        if ("imaging" in stages and "trajectory" in stages and "spatial_comparison" in paths
                and "reference_source" in paths):
            trial, imaging = results["trajectory"][0], results["imaging"][0]
            comparison = paths["spatial_comparison"]
            source = paths["reference_source"]
            cohort = extra/"ispy1-ftv.json"
            def timeline_signature():
                manifest = read_json(source)
                return {"comparison":self.store.digest(comparison), "source":self.store.digest(source),
                        "cohort":self.store.digest(cohort),
                        "reference_files":{name:self.store.digest(source.parent/name) for name in manifest["files"]}}
            try:
                before = timeline_signature()
                def publish_timeline(out):
                    value = trajectory_timeline.publish(imaging.directory,trial.result,trial.key,cohort,comparison,
                                                        source,source.parent,out)
                    if timeline_signature() != before:
                        raise OSError("Timeline inputs changed during processing")
                    return value
                artifact = self.stage("imaging_timeline", {"imaging":imaging.key,"trajectory":trial.key,**before},
                                      publish_timeline)
                if timeline_signature() != before:
                    raise OSError("Timeline inputs changed during publication")
                stages["imaging_timeline"] = str(artifact.directory)
            except Exception as exc:
                errors["imaging_timeline"] = f"{type(exc).__name__}: {exc}"
        if ("trajectory" in stages and "cellgamma_eligibility" in paths
                and "cellgamma_comparator" in paths):
            trial = results["trajectory"][0]
            eligibility = paths["cellgamma_eligibility"]
            comparator = paths["cellgamma_comparator"]
            rna = paths.get("cellgamma_rna_benchmark")
            adapter = paths.get("cellgamma_adapter")
            cohort = extra/"ispy1-ftv.json"
            def candidate_signature():
                signature = {"eligibility":self.store.digest(eligibility),
                             "comparator":self.store.digest(comparator), "cohort":self.store.digest(cohort)}
                if rna and rna.is_file():
                    signature["rna_benchmark"] = self.store.digest(rna)
                if adapter and adapter.is_file():
                    signature["adapter"] = self.store.digest(adapter)
                return signature
            try:
                before = candidate_signature()
                def publish_candidate(out):
                    value = cellgamma_trajectory.publish(eligibility,comparator,cohort,trial.key,out,rna)
                    if candidate_signature() != before:
                        raise OSError("Candidate inputs changed during processing")
                    return value
                artifact = self.stage("cellgamma_forecast", {"trajectory":trial.key,**before}, publish_candidate)
                if candidate_signature() != before:
                    raise OSError("Candidate inputs changed during publication")
                stages["cellgamma_forecast"] = str(artifact.directory)
            except Exception as exc:
                errors["cellgamma_forecast"] = f"{type(exc).__name__}: {exc}"
        if "trajectory" in stages and "cellgemma_status" in paths:
            trial = results["trajectory"][0]
            status = paths["cellgemma_status"]
            eligibility = paths.get("cellgamma_v2_ledger") or paths["cellgamma_eligibility"]
            def cellgemma_signature():
                signature = {"status":self.store.digest(status), "eligibility":self.store.digest(eligibility)}
                for name in ("condition-map.json", "feature-spec.json"):
                    sibling = status.parent/name
                    if sibling.is_file():
                        signature[name] = self.store.digest(sibling)
                for key in ("cellgemma_prompt_audit", "cellgemma_patient_audit", "cellgemma_decoder_parity",
                            "cellgemma_reference_receipt", "cellgemma_reference_tokenizer"):
                    candidate = paths.get(key)
                    if candidate and candidate.is_file():
                        signature[key] = self.store.digest(candidate)
                if "cellgemma_reference_receipt" in paths:
                    for name in ("config.json", "model.safetensors", "mean_delta_global.json", "controls_sample.json"):
                        signature["decoder/" + name] = self.store.digest(paths["cellgemma_decoder_assets"] / name)
                return signature
            try:
                before = cellgemma_signature()
                def publish_cellgemma(out):
                    value = cellgemma_trajectory.publish(status, eligibility, trial.key, out,
                                patient_audit=paths.get("cellgemma_patient_audit"),
                                reference_receipt=paths.get("cellgemma_reference_receipt"),
                                decoder=paths.get("cellgemma_decoder_assets"),
                                tokenizer_path=paths.get("cellgemma_reference_tokenizer"))
                    if cellgemma_signature() != before:
                        raise OSError("CellGemma evidence changed during processing")
                    return value
                artifact = self.stage("cellgemma_forecast", {"trajectory":trial.key,**before}, publish_cellgemma)
                stages["cellgemma_forecast"] = str(artifact.directory)
            except Exception as exc:
                errors["cellgemma_forecast"] = f"{type(exc).__name__}: {exc}"
        if read_json(job) != spec:
            raise OSError("Study job changed during run")
        return {"status":"failed" if errors else "published", "stages":stages,"errors":errors,
                "scope":"longitudinal trial forecasts and independently indexed cBioPortal molecular evidence"}


def main(argv=None):
    return cohort_bridge.main(argv, harness_factory=TrajectoryHarness, inbox_default="config/trajectory-inbox",
                              state_default="artifacts/trajectory-study", description=__doc__)


if __name__ == "__main__":
    raise SystemExit(main())
