"""End-to-end PK/PD experiment for lapatinib analog plus mRNA vaccine."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from onkorag.integrations.exposure import simulate_two_compartment
from onkorag.integrations.pk_pd import (
    calibrated_profile,
    free_tumor_profile,
    load_cell,
    load_pk,
    load_tdm,
    lnp_profile,
    occupancy,
    safe_dose_for_occupancy,
    tmdd_occupancy,
)
from onkorag.workflows.vaccine_design_simulation import _scenario, _simulate

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "experiments/vaccine-design/VAX-00000.json"
OUT = ROOT / "experiments/hybrid-pk-experiment"
HOURS = [index * 6.0 for index in range(0, 150 * 4 + 1)]


def _day_value(times_h, values, day):
    return float(np.interp(float(day) * 24.0, times_h, values))


def _time_course(record, dose_mg, calibration_factor, hours, doses):
    local = dict(record)
    local["dose_mg"] = float(dose_mg)
    local["doses"] = int(doses)
    times_h = [float(value) for value in hours]
    plasma = simulate_two_compartment(local, times_h)
    plasma = [value * calibration_factor for value in plasma]
    free = free_tumor_profile(plasma, record)
    return times_h, plasma, free


def run():
    design = json.loads(DESIGN.read_text())
    scenario = _scenario("VAX-00000")
    reference = load_pk("lapatinib")
    reference_cmax = load_tdm("lapatinib")["cmax_mg_L"]
    standard = calibrated_profile(reference, reference_cmax)
    calibration = standard["calibration_factor"]
    analog_ic50 = load_cell("lapatinib-343944a27f28e035")["ic50_uM"] * 1e-6
    lapatinib_ic50 = load_cell("lapatinib")["ic50_uM"] * 1e-6
    safe = safe_dose_for_occupancy(reference, analog_ic50,
                                   scenario["drug"]["safe_target_occupancy"], reference_cmax)

    conditions = {}
    for name, dose, allowed in (
        ("lapatinib_standard", 1250.0, False),
        ("analog_full", 1250.0, False),
        ("analog_safe", safe["safe_dose_mg"], True),
        ("analog_insufficient", 50.0, False),
    ):
        times_h, plasma, free = _time_course(reference, dose, calibration, HOURS, 14)
        occupancy_values = [occupancy(value, analog_ic50 if "analog" in name else lapatinib_ic50)
                            for value in free]
        peak_occupancy = max(occupancy_values)
        # TMDD comparison at steady state for the standard and safe doses
        tmdd_values = tmdd_occupancy(free, times_h, analog_ic50 if "analog" in name else lapatinib_ic50)
        conditions[name] = {
            "dose_mg": dose,
            "free_tumor_cmax_M": max(free),
            "peak_simple_target_occupancy": peak_occupancy,
            "peak_tmdd_target_occupancy": max(tmdd_values) if tmdd_values else None,
            "hybrid_allowed": allowed,
            "decision": ("hybrid_feasible" if allowed else
                         "parent_or_exposure_insufficient" if name == "lapatinib_standard" else
                         "too_toxic_at_full_dose" if name == "analog_full" else
                         "insufficient_exposure"),
            "mapped_treatment": ("hybrid" if name == "analog_safe" else
                                 "modified_candidate_required" if name == "lapatinib_standard" else
                                 "reduce_to_safe_dose" if name == "analog_full" else
                                 "hybrid_not_feasible"),
        }
    # Safe-dose occupancy profile used by the hybrid model.
    times_h, plasma, free = _time_course(reference, safe["safe_dose_mg"], calibration, HOURS, 14)
    occupancy_profile = [occupancy(value, analog_ic50) for value in free]
    def occupancy_by_day(day):
        return _day_value(times_h, occupancy_profile, day)
    lnp = lnp_profile(42.0, 56.0, anti_peg=0.5)
    def vaccine_antigen_by_day(day):
        return _day_value(lnp["times_days"], lnp["antigen"], day) / lnp["peak_antigen"]

    fit = design["vaccine"]["fit"]
    kwargs = dict(alpha_factor=design["factors"]["alpha_antigen_abundance"],
                  boltz_factor=design["factors"]["boltz_target_engagement"],
                  cellgemma_factor=design["factors"]["cellgemma_analog_response"],
                  manufacturing_delay=28.0, lnp_biodistribution=0.7, cd4_help=0.6)
    static = _simulate(scenario, fit, 13.0, 14.0, 28.0, **kwargs)
    pk_only = _simulate(scenario, fit, 13.0, 14.0, 28.0, occupancy_by_day=occupancy_by_day, **kwargs)
    pk_lnp = _simulate(scenario, fit, 13.0, 14.0, 28.0, occupancy_by_day=occupancy_by_day,
                       vaccine_antigen_by_day=vaccine_antigen_by_day, **kwargs)
    safe_arms = {
        "hybrid": pk_lnp,
        "analog_only": _simulate(scenario, fit, 13.0, None, None,
                                 occupancy_by_day=occupancy_by_day, **kwargs),
        "vaccine_only": _simulate(scenario, fit, None, 14.0, 28.0,
                                  vaccine_antigen_by_day=vaccine_antigen_by_day, **kwargs),
        "untreated": _simulate(scenario, fit, None, None, None, **kwargs),
    }
    payload = {
        "clinical_release": False,
        "status": "hybrid_pk_experiment",
        "reference": {
            "lapatinib_reference_cmax_mg_L": reference_cmax,
            "lapatinib_ic50_uM": lapatinib_ic50 * 1e6,
            "analog_ic50_uM": analog_ic50 * 1e6,
            "calibration_factor": calibration,
            "partition": 0.5,
            "tmdd": "declared optional ODE; not measured",
        },
        "safe_dose": safe,
        "conditions": conditions,
        "lnp": {"peak_antigen": lnp["peak_antigen"], "anti_peg": lnp["anti_peg"],
                "prime_day": lnp["prime_day"], "boost_day": lnp["boost_day"]},
        "simulation": {
            "static_scenario": _summary(static),
            "pk_occupancy_only": _summary(pk_only),
            "pk_occupancy_and_lnp": _summary(pk_lnp),
            "safe_condition_arms": {name: _summary(rows) for name, rows in safe_arms.items()},
            "safe_hybrid_beats_both": (
                _summary(safe_arms["hybrid"])["day84_cm3"] < _summary(safe_arms["analog_only"])["day84_cm3"]
                and _summary(safe_arms["hybrid"])["day84_cm3"] < _summary(safe_arms["vaccine_only"])["day84_cm3"]
            ),
        },
        "notes": [
            "Lapatinib PK is a declared reference approximation; the analog is a parent-PK proxy.",
            "Analog IC50 is the VAX-00000 scenario model value, not a measured assay.",
            "TMDD is optional and uses assumed target turnover / binding rates.",
            "LNP/mRNA model is a declared reduced-order model, not measured biodistribution.",
        ],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return payload


def _summary(rows):
    return {
        "day84_cm3": next(row["volume_cm3"] for row in rows if row["day"] == 84),
        "day150_cm3": next(row["volume_cm3"] for row in rows if row["day"] == 150),
        "day84_resistant_fraction": next(row["resistant_cm3"] for row in rows if row["day"] == 84)
        / max(next(row["volume_cm3"] for row in rows if row["day"] == 84), 1e-9),
        "day84_t_cells": next(row["t_cells"] for row in rows if row["day"] == 84),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
