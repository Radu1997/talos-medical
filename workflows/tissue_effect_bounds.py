"""Partial-identification bounds for a structure/target tissue effect.

The model is deliberately simple and explicitly assumption-driven:

    V(t) = V0 * exp((g - k * e) * t)

where g is an assumed untreated growth rate, k an assumed maximum kill rate and
e target engagement in [0, 1].  Given an observed V(t) it reports the target
engagement required for each k scenario, and whether that scenario can explain
the observation.  These are bounds under stated assumptions, not measurements.
"""
from __future__ import annotations

import math


def bounds(baseline_cm3, latest_cm3, days, growth_rate_per_day,
           kill_rate_scenarios=(0.05, 0.10, 0.20, 0.40), max_engagement=1.0):
    if not baseline_cm3 or baseline_cm3 <= 0 or latest_cm3 is None or latest_cm3 < 0:
        return {"status": "unavailable", "reason": "non-positive or missing volume"}
    if not days or days <= 0:
        return {"status": "unavailable", "reason": "missing time horizon"}
    if growth_rate_per_day is None or growth_rate_per_day < 0:
        return {"status": "unavailable", "reason": "missing untreated growth rate"}
    observed_rate = math.log(max(latest_cm3, 1e-9) / baseline_cm3) / days
    scenarios = []
    for kill in kill_rate_scenarios:
        if kill <= 0:
            continue
        engagement = (growth_rate_per_day - observed_rate) / kill
        scenarios.append({
            "max_kill_rate_per_day": kill,
            "required_engagement": engagement,
            "feasible": 0.0 <= engagement <= max_engagement,
        })
    feasible = [row for row in scenarios if row["feasible"]]
    return {
        "status": "bounds_only",
        "clinical_release": False,
        "observed_net_rate_per_day": observed_rate,
        "observed_days": days,
        "assumed_untreated_growth_rate_per_day": growth_rate_per_day,
        "scenarios": scenarios,
        "interpretation": (
            "Required target engagement under each assumed maximum kill rate. "
            "Feasible means only that the scenario can reproduce the observed "
            "volume change; it does not establish that the target caused it."
        ),
        "feasible_scenarios": len(feasible),
        "abstain": True,
    }
