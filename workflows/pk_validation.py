"""PK calibration check for the lapatinib reference model."""
from __future__ import annotations

import json
import math
from pathlib import Path

from onkorag.integrations.pk_pd import calibrated_profile, load_pk, load_tdm

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/pk-validation"


def run():
    record = load_pk("lapatinib")
    reference_cmax = load_tdm("lapatinib")["cmax_mg_L"]
    profile = calibrated_profile(record, reference_cmax)
    half_life = math.log(2.0) * float(record["vd_L"]) / float(record["clearance_L_h"])
    payload = {
        "clinical_release": False,
        "status": "limited_pk_calibration_check",
        "drug": "lapatinib",
        "reference_cmax_mg_L": reference_cmax,
        "model_cmax_before_calibration_mg_L": max(profile["model_mg_L"]),
        "model_cmax_after_calibration_mg_L": profile["cmax_mg_L"],
        "calibration_factor": profile["calibration_factor"],
        "model_half_life_h": half_life,
        "independent_validation": False,
        "reason": ("Cmax was used for calibration; no independent concentration-time "
                   "dataset or measured analog PK was available."),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return payload


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
