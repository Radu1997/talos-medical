"""Select retrospective experiments from the current release's evidence coverage."""
from collections import defaultdict
import hashlib
import json
import math

from onkorag.workflows.treatment_bridge import KINDS


PROTOCOLS = {
    "rna_response": (
        "Compare frozen CellGemma expression changes with matched control/treated measurements.",
        "Assay-specific mean-shift prior, evaluated on the same genes and controls.",
        "Prespecify a common expression scale and gene set. On an independent donor split, "
        "require the donor-bootstrap interval for the reduction in mean absolute error versus the prior "
        "to exclude zero. Report each assay separately.",
    ),
    "interaction": (
        "Evaluate reversible inhibition estimates against independent measured co-exposure effects.",
        "No-interaction ratio of one, for the same partner, enzyme, exposure and outcome definition.",
        "Require independently measured compatible ratios. Compare absolute log-ratio errors with "
        "the comparator on held-out co-exposures. Require the paired uncertainty interval for error "
        "reduction to exclude zero. An in vitro inhibition input cannot serve as its own test outcome.",
    ),
    "toxicity": (
        "Evaluate the in vitro selectivity margin on an independently measured assay pair.",
        "Training-only median log margin for the matched assay, tissue contexts and time window.",
        "Use donor- or experiment-grouped holdout, predeclare assay comparability and censoring, and "
        "require the paired interval for held-out log-margin error reduction to exclude zero. "
        "This endpoint measures in vitro selectivity.",
    ),
    "careplan": (
        "Evaluate recovery of recorded CarePlan activities from pre-decision patient bundles.",
        "Training-only activity prevalence baseline with thresholds fixed on validation patients.",
        "Freeze as-of features, label definitions, thresholds and patient splits. Report held-out "
        "micro-F1 and exact set agreement per study. Require a positive paired patient-bootstrap "
        "lower bound on micro-F1 gain. Exclude treatment-conditioned features and label-bearing records.",
    ),
}


def _id(study, kind, intervention):
    key = json.dumps(["experiment.v1", study, kind, intervention], separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(key.encode()).hexdigest()


def _specimen(row):
    return (row["patient"], row["sample"], row.get("volume_sha256", row.get("sha256")))


def _paired_rna(records):
    """Count matched endpoints with distinct observation and prediction sources."""
    groups = defaultdict(lambda: defaultdict(set))
    for row in records:
        result = row.get("result", {})
        axis = tuple(result.get(k) for k in ("gene", "assay", "unit", "timepoint", "control_ref"))
        value = result.get("value")
        if not (all(axis) and type(value) in (float, int) and math.isfinite(value)):
            continue
        if row.get("source_sha256"):
            groups[(row.get("region"), *axis)][row["evidence_class"]].add(row["source_sha256"])
    return sum(any(
        m != p for m in group["measured"] for p in group["modeled"]
    ) for group in groups.values())


def _cases(renderer, treatment, requests):
    study = renderer["study"]
    if study != treatment["study"]:
        raise ValueError("Treatment and renderer studies differ")
    volumes = {_specimen(row): row for row in renderer["volumes"]}
    if len(volumes) != len(renderer["volumes"]) or any(row["study"] != study for row in volumes.values()):
        raise ValueError("Invalid renderer volume identity")
    cases = defaultdict(set)
    observations = defaultdict(list)
    request_ids = defaultdict(set)
    for row in treatment.get("associations", []):
        case, intervention, kind = _specimen(row), row["intervention"], row["kind"]
        if row["study"] != study or case not in volumes or kind not in KINDS or not intervention:
            raise ValueError("Treatment association differs from the release scope")
        cases[case].add(intervention)
        observations[case, intervention, kind].append(row)
    for row in requests:
        if row["study"] != study:
            raise ValueError("Evidence request belongs to another study")
        if row["topic"] == "rendered_specimen" or row.get("status", "open") != "open":
            continue
        case, intervention, kind = _specimen(row), row.get("intervention"), row["topic"]
        if case not in volumes or kind not in KINDS:
            raise ValueError("Evidence request differs from the release scope")
        if intervention:
            cases[case].add(intervention)
        request_ids[case, intervention, kind].add(row["id"])
    cohorts = defaultdict(list)
    for case in sorted(volumes):
        for intervention in sorted(cases[case]) if cases[case] else [None]:
            cohorts[intervention].append(case)
    return volumes, cohorts, observations, request_ids


def build_experiment_queue(renderer, treatment, requests, *, careplan_benchmarks=()):
    """Return a reproducible worklist; every covered case comes from supplied receipts."""
    study = renderer["study"]
    volumes, cohorts, observations, request_ids = _cases(renderer, treatment, requests)
    experiments = []
    assays, paired_donors = set(), set()
    total_pairs = 0
    for intervention, cases in cohorts.items():
        for kind in KINDS:
            cases_with_input, cases_with_pair, linked_requests = [], [], set()
            assay_names = set()
            for case in cases:
                records = observations.get((case, intervention, kind), ())
                linked_requests.update(request_ids.get((case, intervention, kind), ()))
                linked_requests.update(request_ids.get((case, None, kind), ()))
                if records:
                    cases_with_input.append(case)
                assay_names.update(r["result"]["assay"] for r in records if r.get("result", {}).get("assay"))
                if kind == "rna_response":
                    n_pairs = _paired_rna(records)
                    if n_pairs:
                        cases_with_pair.append(case)
                        paired_donors.add(case[0])
                        total_pairs += n_pairs
            assays.update(assay_names)
            paired = set(cases_with_pair)
            one_sided = set(cases_with_input) - paired
            missing = set(cases) - set(cases_with_input)
            target = one_sided or missing or paired
            paired_n = len({c[0] for c in paired})
            coverage = {
                "specimen_interventions": len(cases), "distinct_patients": len({c[0] for c in cases}),
                "cases_with_endpoint_input": len(cases_with_input), "cases_missing_endpoint_input": len(missing),
                "cases_with_candidate_outcome_pair": len(paired), "cases_without_outcome_pair": len(cases) - len(paired),
                "patients_with_candidate_pair": paired_n, "assays": sorted(assay_names),
                "target_patients": len({c[0] for c in target}), "request_ids": sorted(linked_requests),
                "targets": [{"patient": c[0], "sample": c[1], "volume_sha256": c[2]} for c in sorted(target)],
            }
            if intervention is None:
                stage, status = "identify_recorded_exposure", "missing_intervention"
            elif one_sided:
                stage, status = "retrieve_independent_comparator_or_outcome", "incomplete_outcome_pairs"
            elif missing:
                stage, status = "retrieve_endpoint_inputs", "missing_endpoint_inputs"
            else:
                stage, status = "audit_paired_design", "candidate_pairs_available"
            question, comparator, acceptance = PROTOCOLS[kind]
            experiments.append(dict(
                id=_id(study, kind, intervention), kind=kind, intervention=intervention, stage=stage, status=status,
                coverage=coverage, question=question, comparator=comparator, acceptance_rule=acceptance,
                limits=("Source-linked RNA pairs require replicate, split and training-overlap audits."
                        if kind == "rna_response" else "The current treatment receipt stores a calculated ratio. "
                        "A compatible independently observed validation outcome needs a separate receipt."),
            ))
    # Rank by the first actionable dependency and its observed breadth. Ties use fixed identities.
    order = {"audit_paired_design": 0, "retrieve_independent_comparator_or_outcome": 1,
             "retrieve_endpoint_inputs": 2, "identify_recorded_exposure": 3}
    experiments.sort(key=lambda e: (order[e["stage"]], -e["coverage"]["target_patients"],
                                     -e["coverage"]["specimen_interventions"], e["kind"], e["intervention"] or ""))
    valid_studies = {study, (renderer.get("source_study") or {}).get("study")}
    recorded = sorted(({"study": d["study"], "reference": d["reference"],
                        "patients_or_cases": d["details"]["patients_or_cases"]}
                       for d in careplan_benchmarks if d["study"] in valid_studies
                       and d["topic"] == "careplan_benchmark" and d["evidence_class"] == "heldout_evaluation"),
                      key=lambda x: (x["study"], x["reference"]))
    question, comparator, acceptance = PROTOCOLS["careplan"]
    experiments.append(dict(id=_id(study, "careplan", None), kind="careplan", intervention=None,
                            stage="audit_as_of_features_and_patient_split", status=(
                                "aggregate_heldout_report_available" if recorded else "missing_scoped_heldout_report"),
                            coverage={"scoped_heldout_reports": recorded}, question=question, comparator=comparator,
                            acceptance_rule=acceptance, limits="Aggregate benchmark counts cannot establish a "
                            "patient-level join to rendered specimens, feature dates or comparative improvement."))
    for priority, event in enumerate(experiments, start=1):
        event["priority"] = priority
    return {"schema": "experiment-queue.v1", "study": study, "scope": "retrospective_research",
            "ranking_rule": "Treatment work is ordered by paired-design audit, existing inputs needing "
                            "comparators, missing inputs, then unidentified exposures. Ties favour greater "
                            "unique patient coverage, then greater specimen coverage. CarePlan is a separate track.",
            "study_readiness": {"donors": len({c[0] for c in volumes}), "specimens": len(volumes),
                                "assays": sorted(assays), "candidate_rna_outcome_pairs": total_pairs,
                                "patients_with_candidate_rna_pairs": len(paired_donors),
                                "renderer_prerequisite": "available" if volumes else "missing_rendered_specimen",
                                "limitations": ["Donor counts are distinct rendered patients, not independent assay replicates.",
                                                "Input coverage does not establish assay independence, external calibration or power."]},
            "experiments": experiments}
