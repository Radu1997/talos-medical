"""Fit on one cohort, freeze the growth model, then evaluate on an independent cohort."""
from collections import Counter
from importlib.metadata import version
import math
from pathlib import Path
import sys

from onkorag.core import artifacts, numbers
from onkorag.research import atomic_io
from onkorag.research.atomic_io import write_json
from onkorag.workflows import bridge_store, cohort_bridge, transfer_cohorts, transfer_physics, transfer_pilot, transfer_policy
from onkorag.workflows.bridge_store import Store, json_digest, read_json


BASELINE = ("patient", "prior_burden", "baseline_burden", "pre_days", "eligible_regimens")


def register_validation(state, name, binding, rows, release):
    """Commit first-view evidence under the state-directory worker lock. Allow follow-up to arrive once."""
    registry_path = state / "validation-registry.json"
    registry = read_json(registry_path) if registry_path.exists() else {}
    old = registry.get(name)
    if old is not None and old["binding"] != binding:
        raise ValueError("Validation already opened under a different design or cohort")
    origins = {origin.casefold() for origin in binding["origins"]}
    observations = {}
    for row in rows:
        patient = json_digest([binding["namespace"], row["patient"].casefold()])
        refs = row["source_refs"]
        design = json_digest({"episode": {k: v for k, v in row.items()
                                          if k not in ("followup_burden", "followup_days", "source_refs")},
                              "refs": {k: v for k, v in refs.items() if k != "outcome"}})
        outcome = None if row["followup_burden"] is None else json_digest(
            [row["followup_burden"], row["followup_days"], refs["outcome"]])
        prior = old["observations"][patient] if old else None
        if prior and (prior["design"] != design or prior["outcome"] not in (None, outcome)):
            raise ValueError("Previously registered exposure, assignment or observed validation outcome changed")
        observations[patient] = {"design": design, "outcome": outcome}
    for other_name, entry in registry.items():
        if name == other_name:
            continue
        other_origins = {s.casefold() for s in entry["binding"]["origins"]}
        if origins & other_origins or observations.keys() & entry["observations"].keys():
            raise ValueError(f"Validation cohort or patients already opened by {other_name}")
    releases = list(old["releases"]) if old else []
    if release not in releases:
        releases.append(release)
    registration = {"binding": binding, "observations": observations, "releases": releases}
    if registration != old:
        registry[name] = registration
        write_json(registry_path, registry)


class ExperimentHarness(cohort_bridge.Harness):
    """Use the cohort worker's locks, checksummed publication, retries and polling."""

    def __init__(self, state):
        self.store = Store(state)
        self.runtime = {name: version(name) for name in ("numpy", "scipy", "scikit-learn")}
        self.runtime["python"] = sys.version.split()[0]
        self.code = {}
        modules = {"transfer-response-control": [transfer_pilot], "transfer-fit": [transfer_cohorts, transfer_physics],
                   "transfer-rank": [transfer_cohorts, transfer_physics, transfer_policy],
                   "transfer-score": [transfer_physics, transfer_cohorts, transfer_policy], "transfer-gaps": []}
        for stage, sources in modules.items():
            dependencies = [*sources, atomic_io, artifacts, numbers, bridge_store]
            paths = [Path(m.__file__) for m in dependencies] + [Path(__file__)]
            self.code[stage] = json_digest({p.name: self.store.digest(p) for p in paths})

    def process(self, job):
        spec = read_json(job)
        if (not isinstance(spec, dict) or spec.get("schema") != "tumor-transfer-experiment.v1"
                or set(spec) - {"schema", "protocol", "source", "validation", "geo_control", "min_patients", "ridge"}):
            raise ValueError("Expected a tumor-transfer-experiment.v1 job")
        base = job.parent
        path = {key: cohort_bridge.resolve(base, spec[key]) for key in ("protocol", "source", "validation")}
        if len(set(path.values())) != len(path):
            raise ValueError("Use separate protocol, source and validation files")
        protocol = transfer_cohorts.validate_protocol(read_json(path["protocol"]))
        minimum, ridge = spec.get("min_patients", 10), spec.get("ridge", 1.0)
        if type(minimum) is not int or minimum < 2 or type(ridge) not in (int, float) or not math.isfinite(ridge) or ridge <= 0:
            raise ValueError("Use min_patients >= 2 per regimen and positive ridge regularization")
        stages, gaps = {}, []
        result = {"scope": "retrospective_research", "protocol_sha256": json_digest(protocol), "stages": stages}
        tracked = {p: self.store.digest(p) if p.is_file() else None for p in [job, *path.values()]}
        def verify_snapshot():
            for entry, sha in tracked.items():
                current = self.store.digest(entry) if entry.is_file() else None
                if current != sha:
                    raise OSError(f"Transfer input changed during reconciliation: {entry}")
            if read_json(job) != spec or read_json(path["protocol"]) != protocol:
                raise OSError("Transfer protocol or job changed during reconciliation")
        if "geo_control" in spec:
            geo = cohort_bridge.resolve(base, spec["geo_control"])
            inputs = {p: self.store.digest(p) if p.is_file() else None for p in transfer_pilot.pilot_inputs(geo)}
            tracked.update(inputs)
            if all(inputs.values()):
                try:
                    control = self.stage("transfer-response-control", {"geo": {str(k): v for k, v in inputs.items()}},
                                         lambda out: transfer_pilot.run_pilot(geo, out))
                except (OSError, EOFError, ValueError, KeyError, bridge_store.Backoff) as exc:
                    result["control_status"] = "unavailable"
                    gaps.append({"owner": "study", "task": "repair_response_control", "reason": str(exc)})
                else:
                    result["control_status"] = "evaluated"
                    stages["response_control"] = str(control.directory)
            else:
                result["control_status"] = "awaiting_evidence"
                result["control_missing_files"] = [str(p) for p, sha in inputs.items() if not sha]
                gaps.append({"owner": "study", "task": "supply_response_control_files",
                             "paths": result["control_missing_files"]})

        for role in ("source", "validation"):
            if tracked[path[role]] is None:
                gaps.append({"owner": "cohort_selection", "task": f"provide_{role}_cohort", "path": str(path[role]),
                             "required": "Observed serial tumor volumes, timed exposure and predecision eligible regimens"})
        # A registered validation file is first opened for scientific processing after the source fit.
        if tracked[path["source"]]:
            source = transfer_cohorts.load_cohort(path["source"])
            if "raw_source_path" in source:
                tracked[(path["source"].parent / source["raw_source_path"]).resolve()] = source["source_sha256"]
            rows = transfer_cohorts.validate_cohort(source, protocol, role="source")
            counts = Counter(r["regimen"] for r in rows)
            result["source_arm_patients"] = dict(counts)
            if sum(n >= minimum for n in counts.values()) < 2:
                gaps.append({"owner": "cohort_selection", "task": "extend_source_arm_support",
                             "minimum_patients_per_arm": minimum, "minimum_arms": 2})
            else:
                fit = self.stage("transfer-fit", {"source": tracked[path["source"]], "protocol": protocol,
                                                  "min_patients": minimum, "ridge": ridge},
                                 lambda _: transfer_physics.fit_source(rows, horizon_days=protocol["horizon_days"],
                                                                        min_patients=minimum, ridge=ridge))
                stages["frozen_model"] = str(fit.directory)
                result["model_sha256"] = fit.result["model_sha256"]
                if tracked[path["validation"]]:
                    validation = transfer_cohorts.load_cohort(path["validation"])
                    if "raw_source_path" in validation:
                        tracked[(path["validation"].parent / validation["raw_source_path"]).resolve()] = validation["source_sha256"]
                    _, test = transfer_cohorts.validate_cohorts(source, validation, protocol)
                    verify_snapshot()
                    self.external(job, protocol, fit, validation, test, result, tracked[path["validation"]])
                    if result["evaluable_patients"] == 0:
                        gaps.append({"owner": "study", "task": "obtain_supported_factual_outcomes",
                                     "exclusions": result["exclusions"]})
                    if not result["draft_proposals"]:
                        gaps.append({"owner": "cohort_selection", "task": "review_candidate_support_and_ties"})
                    if result["pending_followups"]:
                        gaps.append({"owner": "study", "task": "collect_pending_followup",
                                     "patients": result["pending_followups"]})
                    if result["policy_status"] != "estimated":
                        gaps.append({"owner": "study", "task": "obtain_independent_randomized_policy_evaluation",
                                     "required": "Logged trial assignment probabilities and exact-horizon outcomes"})
        verify_snapshot()
        physics_status = result.get("evaluation_status", "awaiting_validation" if "frozen_model" in stages
                                    else "awaiting_source")
        summary = {"physics_status": physics_status, "stages": dict(stages), "gaps": gaps,
                   "policy_status": result.get("policy_status", "awaiting_external_predictions")}
        def publish_gaps(output):
            write_json(output / "requests.json", gaps)
            write_json(output / "experiment.json", summary)
            return {"open_requests": len(gaps)}
        readiness = self.stage("transfer-gaps", {"summary": summary, "protocol": result["protocol_sha256"]}, publish_gaps)
        result["requests"] = str(readiness.directory / "requests.json")
        result["experiment_queue"] = str(readiness.directory / "experiment.json")
        result["status"] = "awaiting_evidence" if gaps else "complete"
        result["physics_status"] = physics_status
        return result

    def external(self, job, protocol, fit, validation, rows, result, validation_digest):
        # Construct a positive allowlist. The ranking producer has no target regimens, outcomes or propensities.
        features = [{k: row[k] for k in BASELINE} for row in rows]
        identity = {"model": fit.result["model_sha256"], "features": json_digest(features),
                    "namespace": validation["patient_namespace"]}
        binding = {**identity, "protocol": json_digest(protocol), "source_release_and_fit": fit.key,
                   "cohort": validation["cohort_id"], "origins": sorted(validation["origin_ids"]),
                   "ranking_code": self.code["transfer-rank"], "evaluation_code": self.code["transfer-score"]}
        register_validation(self.store.root, job.name, binding, rows,
                            {"release_id": validation["release_id"], "curated_sha256": validation_digest})
        def rank(output):
            predictions = transfer_physics.apply_frozen(fit.result, features)
            proposals = transfer_policy.careplan_proposals(predictions, identity["namespace"], identity["model"])
            write_json(output / "careplan-proposals.json", proposals)
            return predictions
        ranking = self.stage("transfer-rank", identity, rank)
        # Reload the published predictions for the policy contrast. No target fitting takes place.
        ranks = read_json(ranking.directory / "result.json")
        def score(output):
            policy = transfer_policy.evaluate_policy(ranks, rows)
            write_json(output / "policy-value.json", policy)
            return transfer_physics.evaluate_frozen(fit.result, rows)
        scoring = self.stage("transfer-score", {"rankings": ranking.key, "validation_release": validation_digest}, score)
        result["stages"].update(rankings=str(ranking.directory), evaluation=str(scoring.directory))
        result.update(evaluation_status=scoring.result["status"], evaluable_patients=scoring.result["evaluable_patients"],
                      policy_status=read_json(scoring.directory / "policy-value.json")["status"],
                      pending_followups=sum(row["followup_burden"] is None for row in rows),
                      exclusions=scoring.result["exclusions"], draft_proposals=sum(
                          p["status"] == "ranked" for p in ranks["predictions"]),
                      careplans=str(ranking.directory / "careplan-proposals.json"),
                      policy_value=str(scoring.directory / "policy-value.json"))


def main(argv=None):
    return cohort_bridge.main(argv, harness_factory=ExperimentHarness, inbox_default="config/transfer-inbox",
                              state_default="artifacts/transfer-experiment", description=__doc__)


if __name__ == "__main__":
    raise SystemExit(main())
