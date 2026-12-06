"""Simulate assay-level RNA response and compare analogue timelines under one protocol."""
from bisect import bisect_right
import math


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite numeric value")
    return value


def validate_protocol(p):
    grid = p["hours"]
    steps = p["bath"]
    if len(grid) < 2 or [number(x) for x in grid] != sorted(set(grid)) or grid[0] != 0:
        raise ValueError("Hours must start at zero and strictly increase")
    planned = [number(t) for t in p["assessment_hours"]]
    if not planned or planned != sorted(set(planned)) or planned[0] != 0 or planned[-1] != grid[-1]:
        raise ValueError("Assessment hours must span the same horizon")
    starts = [number(s["from_h"]) for s in steps]
    if not starts or starts != sorted(set(starts)) or starts[0] != 0 or starts[-1] >= grid[-1]:
        raise ValueError("Invalid bath schedule")
    if any(number(s["uM"]) < 0 for s in steps) or not any(s["uM"] > 0 for s in steps):
        raise ValueError("At least one positive bath concentration is required")
    if number(p["relaxation_h"]) <= 0 or not p["signature"] or not any(number(w) for w in p["signature"].values()):
        raise ValueError("Expected positive relaxation time and a nonzero signature")
    if any(not isinstance(g, str) or not g or g != g.upper() for g in p["signature"]):
        raise ValueError("Expected uppercase gene symbols")
    if not all(isinstance(p[k], str) and p[k].strip() for k in ("tumor_system", "normal_system", "assay")):
        raise ValueError("The matched assay contexts must be identified")


def signature(receipt, weights):
    if receipt["token_limit_reached"]:
        raise ValueError("Incomplete CellGemma generation")
    axis = dict(zip(receipt["genes"], receipt["log_expression_change"], strict=True))
    return sum(number(w) * number(axis[g]) for g, w in weights.items()) / sum(abs(w) for w in weights.values())


def observed_series(points, horizon):
    values = {}
    for row in points:
        h, value = number(row["h"]), number(row["fraction"])
        if h in values or not 0 <= h <= horizon or not 0 <= value <= 1 or not row["source_ref"]:
            raise ValueError("Invalid or duplicate measured assay point")
        values[h] = value
    return values


def interpolate(values, times, hour):
    if hour in values:
        return values[hour], "measured"
    i = bisect_right(times, hour)
    if i == 0 or i == len(times):
        return None, "missing"
    lo, hi = times[i - 1:i + 1]
    return values[lo] + (values[hi] - values[lo]) * (hour - lo) / (hi - lo), "interpolated"


def simulate(p, responses, observations):
    """Exact first-order response to a piecewise constant nominal in-vitro bath."""
    horizon = p["hours"][-1]
    channels = {k: observed_series(observations.get(k, []), horizon) for k in
                ("tumor_viable_fraction", "normal_injury_fraction")}
    anchors = {k: sorted(v) for k, v in channels.items()}
    planned = p["assessment_hours"]
    if any(t not in planned for times in anchors.values() for t in times):
        raise ValueError("Assay time differs from the frozen assessment schedule")
    bath = {s["from_h"]: s["uM"] for s in p["bath"]}
    hours = sorted(set(p["hours"]).union(bath, *anchors.values()))
    state, area, previous, concentration = 0., 0., 0., bath[0]
    trajectory = []
    for hour in hours:
        dt = hour - previous
        target = 0. if concentration == 0 else responses.get(concentration)
        if dt and state is not None and target is not None:
            tau = p["relaxation_h"]
            movement = -math.expm1(-dt / tau)
            area += target * dt + (state - target) * tau * movement
            state += (target - state) * movement
        elif dt:
            state = None
        concentration = bath.get(hour, concentration)
        point = {"h": hour, "bath_uM": concentration, "modeled_signature": state}
        for k, values in channels.items():
            point[k], point[k + "_kind"] = interpolate(values, anchors[k], hour)
        trajectory.append(point)
        previous = hour
    tumor = channels["tumor_viable_fraction"]
    normal = channels["normal_injury_fraction"]
    pairs = list(zip(anchors["tumor_viable_fraction"], anchors["tumor_viable_fraction"][1:]))
    mean_viable = (sum((b-a) * (tumor[a]+tumor[b])/2 for a,b in pairs) / horizon
                   if anchors["tumor_viable_fraction"] == planned else None)
    peak = max(normal.values()) if anchors["normal_injury_fraction"] == planned else None
    return trajectory, {"mean_modeled_signature": area/horizon if state is not None else None,
                        "mean_tumor_viable_fraction": mean_viable, "peak_assessed_normal_injury": peak}


def rank(rows, parent_id):
    """Return all nondominated candidates under the parent injury ceiling."""
    required = ("mean_modeled_signature", "mean_tumor_viable_fraction", "peak_assessed_normal_injury")
    signature_groups = {}
    for row in rows:
        score = row["metrics"]["mean_modeled_signature"]
        if score is not None:
            signature_groups.setdefault(score, []).append(row["id"])
    priority = [{"mean_modeled_signature": score, "candidate_ids": sorted(signature_groups[score])}
                for score in sorted(signature_groups, reverse=True)]
    complete = {r["id"]: r["metrics"] for r in rows if all(r["metrics"][k] is not None for k in required)}
    if parent_id not in complete:
        return {"status": "awaiting_parent_comparator", "eligible": [], "frontier": [],
                "expression_assay_priority": priority, "excluded_for_injury": []}
    ceiling = complete[parent_id][required[2]]
    scores = {i: (m[required[0]], -m[required[1]], -m[required[2]]) for i,m in complete.items()
              if m[required[2]] <= ceiling}
    frontier = [i for i,v in scores.items() if not any(w != v and all(a >= b for a,b in zip(w,v))
                                                       for w in scores.values())]
    return {"status": "compared" if len(complete) > 1 else "awaiting_analogue",
            "eligible": sorted(scores), "frontier": sorted(frontier), "expression_assay_priority": priority,
            "excluded_for_injury": sorted(set(complete) - set(scores))}
