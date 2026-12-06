"""Publish retrospective regimen proposals and evaluate a prespecified randomized policy contrast."""
from collections import Counter
import math
from urllib.parse import quote
import numpy as np

from onkorag.workflows.bridge_store import json_digest
from onkorag.workflows.transfer_cohorts import HORIZON_ROUNDOFF_DAYS


def careplan_proposals(rankings, namespace, checkpoint):
    """FHIR R4 draft proposals for uniquely ranked cases within observed source support."""
    resources = []
    for prediction in rankings["predictions"]:
        regimen = prediction["top_regimen"]
        if prediction["status"] != "ranked" or not regimen or not prediction["complete_support"]:
            continue
        patient = prediction["patient"]
        resources.append({
            "resourceType": "CarePlan", "id": json_digest([checkpoint, namespace, patient, regimen]),
            "meta": {"tag": [{"system": "urn:onkorag:purpose", "code": "retrospective-research"}]},
            "status": "draft", "intent": "proposal",
            "subject": {"identifier": {"system": "urn:onkorag:patient:" + quote(namespace, safe=""),
                                       "value": patient}},
            "title": "Retrospective tumor-volume experiment",
            "description": f"Lowest predicted tumor burden at day {rankings['horizon_days']:g} among eligible "
                           f"regimens with source support. Frozen model {checkpoint}.",
            "activity": [{"detail": {"kind": "MedicationRequest", "status": "not-started",
                                     "code": {"text": regimen}}}],
        })
    return resources


def evaluate_policy(rankings, rows):
    """Horvitz-Thompson policy value on the independently randomized, rankable population."""
    choices = {p["patient"]: p["top_regimen"] for p in rankings["predictions"]
               if p["status"] == "ranked" and p["complete_support"] and p["top_regimen"]}
    counts = Counter()
    exposure_counts = Counter()
    contributions, learned_weights, baseline_weights = [], [], []
    discordant = 0
    for row in rows:
        patient = row["patient"]
        if patient not in choices:
            continue
        assignment = row.get("randomization")
        if not assignment or assignment["origin"] != "trial_randomization":
            counts["missing_documented_randomization"] += 1
            continue
        arm = assignment["assigned_regimen"]
        discordant += row["regimen"] is not None and arm != row["regimen"]
        exposure_counts[row.get("factual_exclusion") or "eligible_on_time_receipt"] += 1
        if (row.get("followup_burden") is None or row.get("followup_days") is None or
                not math.isclose(row["followup_days"], rankings["horizon_days"], rel_tol=0,
                                 abs_tol=HORIZON_ROUNDOFF_DAYS)):
            counts["missing_exact_horizon_endpoint"] += 1
            continue
        propensity = assignment["probabilities"][arm]
        # The comparator assigns equal probability to each documented eligible candidate.
        baseline_weight = (1 / len(row["eligible_regimens"])) / propensity
        learned_weight = float(choices[patient] == arm) / propensity
        utility = math.log1p(row["baseline_burden"]) - math.log1p(row["followup_burden"])
        if not all(math.isfinite(x) for x in (learned_weight, baseline_weight,
                                               learned_weight * utility, baseline_weight * utility)):
            counts["numerically_unusable_assignment_weight"] += 1
            continue
        contributions.append((utility * learned_weight, utility * baseline_weight))
        learned_weights.append(learned_weight)
        baseline_weights.append(baseline_weight)
    report = {"schema": "randomized-regimen-policy.v1", "status": "insufficient_evidence",
              "objective": "maximize negative log1p(volume / 1 mm3) change at the exact protocol horizon",
              "comparator": "uniform among each patient's documented eligible regimens",
              "estimand": "intention_to_treat_among_rankable_patients",
              "assigned_received_discordance_among_randomized_rankable": discordant,
              "exposure_status_among_randomized_rankable": dict(exposure_counts),
              "validation_patients": len(rows), "rankable_patients": len(choices),
              "eligible_with_assignment_and_outcome": len(contributions),
              "matched_assignments": sum(w > 0 for w in learned_weights), "gaps": dict(counts)}
    if len(contributions) != len(choices) or len(contributions) < 2 or not any(learned_weights):
        return report
    values = np.asarray(contributions)
    gain = values[:, 0] - values[:, 1]
    random = np.random.default_rng(20261202)
    samples = [np.mean(random.choice(gain, len(gain), replace=True)) for _ in range(2000)]
    def effective_size(weights):
        scaled = np.asarray(weights) / max(weights)
        return float(scaled.sum() ** 2 / (scaled @ scaled))
    interval = np.quantile(samples, [.025, .975]).tolist()
    comparison = "inconclusive"
    if interval[0] > 0:
        comparison = "higher_estimated_utility_than_uniform"
    elif interval[1] < 0:
        comparison = "lower_estimated_utility_than_uniform"
    return {**report, "status": "estimated", "mean_policy_utility": float(values[:, 0].mean()),
            "mean_comparator_utility": float(values[:, 1].mean()), "difference": float(gain.mean()),
            "patient_bootstrap_95pct": interval, "comparison_on_rankable_patients": comparison,
            "effective_sample_size": effective_size(learned_weights),
            "comparator_effective_sample_size": effective_size(baseline_weights)}
