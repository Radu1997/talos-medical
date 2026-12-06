"""Generate a synthetic randomized trial for treatment-policy harness tests."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from onkorag.integrations.synthetic_physics import kinetic_burden
from onkorag.workflows.biochemical_response import biochemical_effect

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/synthetic-rct"
ARMS = ("A", "B", "A+B")
TAU_A = 0.18
TAU_B = 0.12
TAU_INTERACTION = 0.06


def unit(*parts):
    text = "|".join(str(part) for part in parts).encode()
    return int.from_bytes(hashlib.sha256(text).digest()[:8], "big") / 2**64


def outcome(baseline, a, b, m, arm):
    effect = biochemical_effect(a, b, m)
    if arm == "A":
        treatment = 0.25 + 0.45 * (a if a is not None else 0.0)
    elif arm == "B":
        treatment = 0.25 + 0.45 * ((b if b is not None else 0.55) - 0.55)
    else:
        treatment = 0.25 + 0.20 * (a if a is not None else 0.0)             + 0.20 * ((b if b is not None else 0.55) - 0.55) + 0.02
    decay = 2.0 * math.exp(effect + treatment)
    growth = 0.2 * math.exp(-effect)
    return float(kinetic_burden(84, baseline, 150.0, 0.8, decay, growth))


def main(n=1200):
    records = []
    for index in range(n):
        pid = f"RCT-{index:05d}"
        baseline = 2.0 + 100.0 * unit("rct-base", pid) ** 1.4
        a = -1.0 + 2.0 * unit("rct-A", pid) if unit("rct-A-present", pid) > 0.15 else None
        b = 0.35 + 0.40 * unit("rct-B", pid) if unit("rct-B-present", pid) > 0.15 else None
        m = 0.02 * (2.0 * unit("rct-M", pid) - 1.0)
        er = unit("rct-er", pid) > 0.45
        her2 = unit("rct-her2", pid) > 0.8
        grade = 1 + int(unit("rct-grade", pid) * 3)
        potential = {arm: outcome(baseline, a, b, m, arm) for arm in ARMS}
        arm = ARMS[min(2, int(unit("rct-arm", pid) * 3))]
        toxicity = min(4, max(1, int(round(1 + 2 * unit("rct-tox", pid) + (0.5 if arm == "A+B" else 0.0)))))
        records.append({
            "patient_id": pid, "synthetic_person": True, "same_patient": False,
            "eligible_for_training": False, "clinical_release": False,
            "arm": arm,
            "features": {"baseline_ftv_cm3": baseline,
                         "er": "Positive" if er else "Negative",
                         "pr": "Positive" if unit("rct-pr", pid) > 0.5 else "Negative",
                         "her2": "Positive" if her2 else "Negative", "grade": grade,
                         "A": a, "B": b, "M": m},
            "potential_ftv_cm3": potential,
            "observed_ftv_cm3": potential[arm],
            "observed_log_ratio": math.log(potential[arm] / baseline),
            "toxicity_grade": toxicity,
            "outcome_source": "deterministic_simulation",
        })
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cohort.jsonl").write_text("".join(
        json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in records), encoding="utf-8")
    counts = {arm: sum(row["arm"] == arm for row in records) for arm in ARMS}
    manifest = {"schema": "synthetic-rct.v1", "clinical_release": False,
                "synthetic_person": True, "same_patient": False, "records": n,
                "arms": counts, "tau_A": TAU_A, "tau_B": TAU_B,
                "tau_interaction": TAU_INTERACTION,
                "note": "Synthetic randomized trial for policy-harness tests only."}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    verification = {"records": len(records), "arms": counts,
                    "potential_complete": all(len(row["potential_ftv_cm3"]) == 3 for row in records),
                    "flags": all(row["synthetic_person"] and not row["same_patient"]
                                 and not row["eligible_for_training"] and not row["clinical_release"]
                                 for row in records)}
    (OUT / "verification.json").write_text(json.dumps(verification, indent=2, sort_keys=True) + "\n")
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()
