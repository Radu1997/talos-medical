"""Cohort, uncertainty, threshold, ablation and negative-control analyses."""
from __future__ import annotations

import copy
import json
import math
import random
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from onkorag.workflows.vaccine_design_simulation import (
    _boltz_target_engagement_factor,
    _cellgemma_factor,
    _scenario,
    _simulate,
    cellgemma_candidate,
    target_structure,
)

ROOT = Path(__file__).resolve().parents[3]
SCENARIOS = ROOT / "experiments/hybrid-vaccine-scenarios/scenarios.jsonl"
DESIGN = ROOT / "experiments/vaccine-design/VAX-00000.json"
OUT = ROOT / "experiments/vaccine-analysis-suite"
DELAY = 28.0
LNP = 0.7
CD4 = 0.6
ANTIGEN_LOSS = 0.001
HLA_LOSS = 0.0005
PRE_EXISTING = 0.02


def _write(name, payload):
    directory = OUT / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return directory


def _fitness(scenario):
    immune = scenario["immune"]
    binding_quality = (min(1.0, immune["neoantigen_count"] / 20.0)
                       * min(1.0, immune["clonal_neoantigen_count"] / 10.0)
                       * immune["hla_coverage"])
    return float(np.clip(0.55 * binding_quality + 0.2 * immune["cd8_infiltration"]
                         + 0.15 * immune["ifng_signature"] + 0.10 * immune["hla_coverage"], 0.2, 0.95))


def _run_arm(scenario, fitness, analog_days, prime_day, boost_day, *,
             alpha=1.0, boltz=1.0, cellgemma=1.0, delay=DELAY, lnp=LNP, cd4=CD4,
             checkpoint=False, pre=PRE_EXISTING, antigen_loss=ANTIGEN_LOSS,
             hla_loss=HLA_LOSS, exhaustion=True, killing=0.04):
    return _simulate(
        scenario, fitness, analog_days, prime_day, boost_day,
        alpha_factor=alpha, boltz_factor=boltz, cellgemma_factor=cellgemma,
        manufacturing_delay=delay, lnp_biodistribution=lnp, cd4_help=cd4,
        checkpoint_blockade=checkpoint, pre_existing_resistant_fraction=pre,
        antigen_loss_rate=antigen_loss, hla_loss_rate=hla_loss,
        exhaustion_enabled=exhaustion, t_cell_killing=killing,
    )


def _day84(rows):
    row = next(item for item in rows if item["day"] == 84)
    return {
        "day84_cm3": row["volume_cm3"],
        "day84_resistant_fraction": row["resistant_cm3"] / max(row["volume_cm3"], 1e-9),
        "day84_t_cells": row["t_cells"],
    }


def _day150(rows):
    row = next(item for item in rows if item["day"] == 150)
    return {"day150_cm3": row["volume_cm3"]}


def cohort_analysis():
    scenarios = [json.loads(line) for line in SCENARIOS.read_text().splitlines() if line]
    target_cache = {}
    rows = []
    for scenario in scenarios:
        target = scenario["tumor"]["target_gene"]
        if target not in target_cache:
            structure = target_structure(target)
            candidate = cellgemma_candidate(target)
            target_cache[target] = (
                _boltz_target_engagement_factor(structure),
                _cellgemma_factor(candidate),
            )
        boltz, cellgemma = target_cache[target]
        fitness = _fitness(scenario) if scenario["vaccine_feasible"] else 0.0
        arms = {
            "hybrid": _run_arm(scenario, fitness, 13.0, 14.0, 28.0,
                               boltz=boltz, cellgemma=cellgemma, checkpoint=False),
            "hybrid_checkpoint": _run_arm(scenario, fitness, 13.0, 14.0, 28.0,
                                          boltz=boltz, cellgemma=cellgemma, checkpoint=True),
            "analog_only": _run_arm(scenario, fitness, 13.0, None, None,
                                    boltz=boltz, cellgemma=cellgemma),
            "vaccine_only": _run_arm(scenario, fitness, None, 14.0, 28.0,
                                     boltz=boltz, cellgemma=cellgemma),
            "untreated": _run_arm(scenario, fitness, None, None, None,
                                  boltz=boltz, cellgemma=cellgemma),
        }
        summary = {name: {**_day84(values), **_day150(values)} for name, values in arms.items()}
        hybrid = summary["hybrid"]["day84_cm3"]
        analog = summary["analog_only"]["day84_cm3"]
        vaccine = summary["vaccine_only"]["day84_cm3"]
        untreated = summary["untreated"]["day84_cm3"]
        multiplicative_expected = analog * vaccine / untreated
        additive_expected = analog + vaccine - untreated
        rows.append({
            "scenario_id": scenario["scenario_id"],
            "scenario_class": scenario["scenario_class"],
            "target": target,
            "vaccine_feasible": scenario["vaccine_feasible"],
            "vaccine_fitness": fitness,
            "vaccine_applied": scenario["vaccine_feasible"],
            "boltz_factor": boltz,
            "cellgemma_factor": cellgemma,
            **{f"{name}_day84_cm3": summary[name]["day84_cm3"] for name in summary},
            **{f"{name}_day150_cm3": summary[name]["day150_cm3"] for name in summary},
            "hybrid_beats_analog": summary["hybrid"]["day84_cm3"] < summary["analog_only"]["day84_cm3"],
            "hybrid_beats_vaccine": summary["hybrid"]["day84_cm3"] < summary["vaccine_only"]["day84_cm3"],
            "hybrid_beats_both": (summary["hybrid"]["day84_cm3"] < summary["analog_only"]["day84_cm3"]
                                  and summary["hybrid"]["day84_cm3"] < summary["vaccine_only"]["day84_cm3"]),
            "multiplicative_expected_cm3": multiplicative_expected,
            "multiplicative_ratio": hybrid / multiplicative_expected,
            "additive_expected_cm3": additive_expected,
            "additive_difference_cm3": hybrid - additive_expected,
        })
    by_class = {}
    for cls in sorted({row["scenario_class"] for row in rows}):
        subset = [row for row in rows if row["scenario_class"] == cls]
        entry = {"n": len(subset), "hybrid_beats_both": sum(row["hybrid_beats_both"] for row in subset)}
        for arm in ("hybrid", "hybrid_checkpoint", "analog_only", "vaccine_only", "untreated"):
            values = sorted(row[f"{arm}_day84_cm3"] for row in subset)
            entry[arm + "_median_day84_cm3"] = values[len(values) // 2] if values else None
        ratios = sorted(row["multiplicative_ratio"] for row in subset)
        differences = sorted(row["additive_difference_cm3"] for row in subset)
        entry["multiplicative_ratio_median"] = ratios[len(ratios) // 2] if ratios else None
        entry["multiplicative_ratio_below_1"] = sum(row["multiplicative_ratio"] < 1 for row in subset)
        entry["additive_difference_median_cm3"] = differences[len(differences) // 2] if differences else None
        entry["additive_difference_below_0"] = sum(row["additive_difference_cm3"] < 0 for row in subset)
        by_class[cls] = entry
    summary = {
        "clinical_release": False,
        "status": "synthetic_cohort_simulation",
        "n_scenarios": len(rows),
        "by_class": by_class,
        "overall": {
            "hybrid_beats_both": sum(row["hybrid_beats_both"] for row in rows),
            "hybrid_beats_analog": sum(row["hybrid_beats_analog"] for row in rows),
            "hybrid_beats_vaccine": sum(row["hybrid_beats_vaccine"] for row in rows),
        },
        "note": "All arms are simulated with generic cohort factors; no clinical evidence.",
    }
    directory = _write("cohort", summary)
    (directory / "cohort.jsonl").write_text("\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n")
    return summary


def monte_carlo(n=1000):
    design = json.loads(DESIGN.read_text())
    scenario = _scenario("VAX-00000")
    base = dict(design["factors"])
    base_fitness = design["vaccine"]["fit"]
    ranges = {
        "vaccine_fitness": (0.20, 0.95),
        "alpha": (0.50, 1.50),
        "boltz": (0.50, 1.30),
        "cellgemma": (0.50, 1.50),
        "delay": (0.0, 56.0),
        "lnp": (0.30, 1.00),
        "cd4": (0.20, 1.00),
        "pre": (0.0, 0.10),
        "antigen_loss": (0.0, 0.005),
        "hla_loss": (0.0, 0.0025),
        "treg": (0.0, 0.5),
        "mdsc": (0.0, 0.5),
    }
    names = list(ranges)
    lower = np.array([ranges[name][0] for name in names])
    upper = np.array([ranges[name][1] for name in names])
    sampler = qmc.LatinHypercube(d=len(names), seed=20261217)
    samples = qmc.scale(sampler.random(n=n), lower, upper)
    outputs = {arm: [] for arm in ("hybrid", "hybrid_checkpoint", "analog_only", "vaccine_only", "untreated")}
    for sample in samples:
        values = dict(zip(names, sample.tolist()))
        scenario_sample = copy.deepcopy(scenario)
        scenario_sample["immune"]["treg_fraction"] = values["treg"]
        scenario_sample["immune"]["mdsc_fraction"] = values["mdsc"]
        kwargs = dict(
            alpha=values["alpha"], boltz=values["boltz"], cellgemma=values["cellgemma"],
            delay=values["delay"], lnp=values["lnp"], cd4=values["cd4"],
            pre=values["pre"], antigen_loss=values["antigen_loss"], hla_loss=values["hla_loss"],
        )
        arms = {
            "hybrid": _run_arm(scenario_sample, values["vaccine_fitness"], 13.0, 14.0, 28.0, **kwargs),
            "hybrid_checkpoint": _run_arm(scenario_sample, values["vaccine_fitness"], 13.0, 14.0, 28.0,
                                          checkpoint=True, **kwargs),
            "analog_only": _run_arm(scenario_sample, values["vaccine_fitness"], 13.0, None, None, **kwargs),
            "vaccine_only": _run_arm(scenario_sample, values["vaccine_fitness"], None, 14.0, 28.0, **kwargs),
            "untreated": _run_arm(scenario_sample, values["vaccine_fitness"], None, None, None, **kwargs),
        }
        for arm, rows in arms.items():
            outputs[arm].append(_day84(rows)["day84_cm3"])
    summary = {
        "clinical_release": False,
        "status": "simulation_monte_carlo",
        "n_samples": n,
        "sampler": "LatinHypercube, seed=20261217",
        "ranges": {name: list(value) for name, value in ranges.items()},
        "percentiles": {},
        "probability_hybrid_best": float(np.mean(np.array(outputs["hybrid"]) < np.array(outputs["analog_only"]))),
    }
    for arm, values in outputs.items():
        summary["percentiles"][arm] = {
            "p2_5": float(np.percentile(values, 2.5)),
            "median": float(np.percentile(values, 50)),
            "p97_5": float(np.percentile(values, 97.5)),
        }
    summary["probability_hybrid_best"] = float(np.mean(
        (np.array(outputs["hybrid"]) < np.array(outputs["analog_only"]))
        & (np.array(outputs["hybrid"]) < np.array(outputs["vaccine_only"]))
    ))
    return _write("monte_carlo", summary), summary


def threshold_grid():
    design = json.loads(DESIGN.read_text())
    scenario = _scenario("VAX-00000")
    alpha = design["factors"]["alpha_antigen_abundance"]
    boltz = design["factors"]["boltz_target_engagement"]
    cellgemma = design["factors"]["cellgemma_analog_response"]
    occupancy_values = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
    icd_values = [0.3, 0.45, 0.6, 0.75, 0.9]
    fitness_values = [0.0, 0.2, 0.4, 0.6, 0.8]
    delay_values = [0.0, 14.0, 28.0, 42.0, 56.0, 70.0, 84.0]
    rows = []
    for occupancy in occupancy_values:
        for icd in icd_values:
            for fitness in fitness_values:
                for delay in delay_values:
                    local = copy.deepcopy(scenario)
                    local["drug"]["safe_target_occupancy"] = occupancy
                    local["drug"]["immunogenic_cell_death_score"] = icd
                    kwargs = dict(alpha=alpha, boltz=boltz, cellgemma=cellgemma, delay=delay)
                    hybrid = _day84(_run_arm(local, fitness, 13.0, 14.0, 28.0, **kwargs))["day84_cm3"]
                    analog = _day84(_run_arm(local, fitness, 13.0, None, None, **kwargs))["day84_cm3"]
                    vaccine = _day84(_run_arm(local, fitness, None, 14.0, 28.0, **kwargs))["day84_cm3"]
                    rows.append({"occupancy": occupancy, "icd": icd, "vaccine_fitness": fitness,
                                 "delay": delay, "hybrid": hybrid, "analog": analog, "vaccine": vaccine,
                                 "beats_both": hybrid < analog and hybrid < vaccine})
    by_delay = {}
    for delay in delay_values:
        subset = [row for row in rows if row["delay"] == delay]
        by_delay[str(delay)] = float(np.mean([row["beats_both"] for row in subset]))
    by_occupancy = {str(value): float(np.mean([row["beats_both"] for row in rows if row["occupancy"] == value]))
                    for value in occupancy_values}
    by_icd = {str(value): float(np.mean([row["beats_both"] for row in rows if row["icd"] == value]))
              for value in icd_values}
    by_fitness = {str(value): float(np.mean([row["beats_both"] for row in rows if row["vaccine_fitness"] == value]))
                  for value in fitness_values}
    summary = {
        "clinical_release": False,
        "status": "simulation_threshold_grid",
        "n_grid": len(rows),
        "overall_beats_both_fraction": float(np.mean([row["beats_both"] for row in rows])),
        "by_delay": by_delay,
        "by_occupancy": by_occupancy,
        "by_icd": by_icd,
        "by_vaccine_fitness": by_fitness,
        "note": "Grid uses VAX-00000 baseline context; it is not a clinical decision surface.",
    }
    directory = _write("thresholds", summary)
    (directory / "grid.jsonl").write_text("\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n")
    return summary


def ablation():
    design = json.loads(DESIGN.read_text())
    scenario = _scenario("VAX-00000")
    fitness = design["vaccine"]["fit"]
    kwargs = dict(alpha=design["factors"]["alpha_antigen_abundance"],
                  boltz=design["factors"]["boltz_target_engagement"],
                  cellgemma=design["factors"]["cellgemma_analog_response"])
    full = _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, checkpoint=True, **kwargs))
    ablations = {
        "full": full,
        "remove_escape": _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, checkpoint=True,
                                         pre=0.0, antigen_loss=0.0, hla_loss=0.0, **kwargs)),
        "remove_exhaustion": _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, checkpoint=True,
                                             exhaustion=False, **kwargs)),
        "remove_checkpoint": _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, checkpoint=False, **kwargs)),
        "remove_lnp": _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, checkpoint=True,
                                      lnp=0.0, **kwargs)),
        "remove_lnp_attenuation": _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, checkpoint=True,
                                                  lnp=1.0, **kwargs)),
        "remove_cd4_help": _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, checkpoint=True,
                                           cd4=0.0, **kwargs)),
        "remove_manufacturing_delay": _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, checkpoint=True,
                                                      delay=0.0, **kwargs)),
    }
    summary = {
        "clinical_release": False,
        "status": "simulation_ablation",
        "full_day84_cm3": full["day84_cm3"],
        "ablations": {name: {**values,
                             "delta_day84_cm3": values["day84_cm3"] - full["day84_cm3"]}
                      for name, values in ablations.items()},
        "note": "Removal is an assumption test, not a biological perturbation.",
    }
    return _write("ablation", summary), summary


def delay_sweep():
    design = json.loads(DESIGN.read_text())
    scenario = _scenario("VAX-00000")
    fitness = design["vaccine"]["fit"]
    kwargs = dict(alpha=design["factors"]["alpha_antigen_abundance"],
                  boltz=design["factors"]["boltz_target_engagement"],
                  cellgemma=design["factors"]["cellgemma_analog_response"])
    rows = []
    for delay in range(0, 85, 7):
        base = _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, delay=float(delay), **kwargs))
        checkpoint = _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0, delay=float(delay),
                                     checkpoint=True, **kwargs))
        rows.append({"delay_days": delay, "hybrid_day84_cm3": base["day84_cm3"],
                     "hybrid_checkpoint_day84_cm3": checkpoint["day84_cm3"]})
    summary = {"clinical_release": False, "status": "simulation_delay_sweep",
               "rows": rows,
               "note": "Assumes analog debulking stays days 0-13; only vaccine manufacturing delay varies."}
    return _write("delay_sweep", summary), summary


def loss_sweep():
    design = json.loads(DESIGN.read_text())
    scenario = _scenario("VAX-00000")
    fitness = design["vaccine"]["fit"]
    kwargs = dict(alpha=design["factors"]["alpha_antigen_abundance"],
                  boltz=design["factors"]["boltz_target_engagement"],
                  cellgemma=design["factors"]["cellgemma_analog_response"], checkpoint=True)
    rows = []
    for pre in (0.0, 0.01, 0.02, 0.05, 0.10):
        for antigen_loss in (0.0, 0.0005, 0.001, 0.002, 0.005):
            for hla_loss in (0.0, 0.00025, 0.0005, 0.001, 0.0025):
                result = _day84(_run_arm(scenario, fitness, 13.0, 14.0, 28.0,
                                         pre=pre, antigen_loss=antigen_loss, hla_loss=hla_loss, **kwargs))
                rows.append({"pre_existing_resistant_fraction": pre,
                             "antigen_loss_rate": antigen_loss, "hla_loss_rate": hla_loss,
                             "day84_cm3": result["day84_cm3"],
                             "day84_resistant_fraction": result["day84_resistant_fraction"]})
    summary = {"clinical_release": False, "status": "simulation_loss_sweep",
               "n_grid": len(rows), "rows": rows,
               "note": "Hybrid-checkpoint arm; grid over escape assumptions."}
    return _write("loss_sweep", summary), summary


def negative_controls():
    design = json.loads(DESIGN.read_text())
    scenario = _scenario("VAX-00000")
    fit = design["vaccine"]["fit"]
    neoantigens = design["vaccine"]["neoantigens"]
    kwargs = dict(alpha=design["factors"]["alpha_antigen_abundance"],
                  boltz=design["factors"]["boltz_target_engagement"],
                  cellgemma=design["factors"]["cellgemma_analog_response"],
                  delay=DELAY, lnp=LNP, cd4=CD4, pre=PRE_EXISTING,
                  antigen_loss=ANTIGEN_LOSS, hla_loss=HLA_LOSS)
    baseline = _day84(_run_arm(scenario, fit, 13.0, 14.0, 28.0, **kwargs))
    # Shuffle the AlphaGenome qualifier relative to IC50 to test paired evidence.
    alphas = [row["alpha_rna_seq_signed_quantile"] for row in neoantigens]
    ics = [row["ic50_nM"] for row in neoantigens]
    shuffled_alphas = list(alphas)
    random.Random(20261217).shuffle(shuffled_alphas)
    quality = float(np.mean([
        max(0.0, 1.0 - ic / 500.0) * float(np.clip(1.0 + 0.35 * alpha, 0.5, 1.5))
        for ic, alpha in zip(ics, shuffled_alphas)
    ]))
    immune = scenario["immune"]
    shuffled_fitness = float(np.clip(0.55 * quality + 0.2 * immune["cd8_infiltration"]
                                     + 0.15 * immune["ifng_signature"] + 0.10 * immune["hla_coverage"], 0.2, 0.95))
    rows = {
        "baseline": baseline,
        "shuffled_neoantigens": _day84(_run_arm(scenario, shuffled_fitness, 13.0, 14.0, 28.0, **kwargs)),
        "zero_t_cell_killing": _day84(_run_arm(scenario, fit, 13.0, 14.0, 28.0, killing=0.0, **kwargs)),
        "zero_vaccine_fitness": _day84(_run_arm(scenario, 0.0, 13.0, 14.0, 28.0, **kwargs)),
    }
    summary = {
        "clinical_release": False,
        "status": "simulation_negative_controls",
        "baseline_fitness": fit,
        "shuffled_fitness": shuffled_fitness,
        "controls": rows,
        "note": "Negative controls test model behavior; they are not biological experiments.",
    }
    return _write("negative_controls", summary), summary


def interaction():
    design = json.loads(DESIGN.read_text())
    scenario = _scenario("VAX-00000")
    fit = design["vaccine"]["fit"]
    kwargs = dict(alpha=design["factors"]["alpha_antigen_abundance"],
                  boltz=design["factors"]["boltz_target_engagement"],
                  cellgemma=design["factors"]["cellgemma_analog_response"],
                  delay=DELAY, lnp=LNP, cd4=CD4, pre=PRE_EXISTING,
                  antigen_loss=ANTIGEN_LOSS, hla_loss=HLA_LOSS)
    arms = {
        "hybrid": _day84(_run_arm(scenario, fit, 13.0, 14.0, 28.0, **kwargs)),
        "analog_only": _day84(_run_arm(scenario, fit, 13.0, None, None, **kwargs)),
        "vaccine_only": _day84(_run_arm(scenario, fit, None, 14.0, 28.0, **kwargs)),
        "untreated": _day84(_run_arm(scenario, fit, None, None, None, **kwargs)),
    }
    h, a, v, u = [arms[name]["day84_cm3"] for name in ("hybrid", "analog_only", "vaccine_only", "untreated")]
    multiplicative_expected = a * v / u
    additive_expected = a + v - u
    summary = {
        "clinical_release": False,
        "status": "simulation_interaction",
        "arms": arms,
        "multiplicative": {
            "expected_cm3": multiplicative_expected,
            "observed_cm3": h,
            "ratio": h / multiplicative_expected,
        },
        "additive": {
            "expected_cm3": additive_expected,
            "observed_cm3": h,
            "difference_cm3": h - additive_expected,
        },
        "note": "Descriptive interaction; not a formal synergy test.",
    }
    return _write("interaction", summary), summary


def run_all():
    cohort_summary = cohort_analysis()
    _write("subgroup", {"clinical_release": False, "status": "subgroup_by_scenario_class",
                        "by_class": cohort_summary["by_class"]})
    mc_directory, mc_summary = monte_carlo()
    threshold_summary = threshold_grid()
    ablation_summary = ablation()[1]
    delay_summary = delay_sweep()[1]
    loss_summary = loss_sweep()[1]
    control_summary = negative_controls()[1]
    interaction_summary = interaction()[1]
    combined = {
        "clinical_release": False,
        "status": "vaccine_analysis_suite",
        "cohort": cohort_summary["overall"],
        "subgroup": cohort_summary["by_class"],
        "monte_carlo": {"probability_hybrid_best": mc_summary["probability_hybrid_best"],
                        "n_samples": mc_summary["n_samples"]},
        "threshold_overall_beats_both_fraction": threshold_summary["overall_beats_both_fraction"],
        "ablation_deltas": {name: value["delta_day84_cm3"]
                            for name, value in ablation_summary["ablations"].items()},
        "delay_min_max_hybrid_cm3": [delay_summary["rows"][0]["hybrid_day84_cm3"],
                                     delay_summary["rows"][-1]["hybrid_day84_cm3"]],
        "loss_sweep_max_day84_cm3": max(row["day84_cm3"] for row in loss_summary["rows"]),
        "negative_control_day84": {name: value["day84_cm3"] for name, value in control_summary["controls"].items()},
        "interaction": {"multiplicative_ratio": interaction_summary["multiplicative"]["ratio"],
                        "additive_difference_cm3": interaction_summary["additive"]["difference_cm3"]},
    }
    (OUT / "summary.json").write_text(json.dumps(combined, indent=2, sort_keys=True) + "\n")
    return combined


if __name__ == "__main__":
    print(json.dumps(run_all(), indent=2))
