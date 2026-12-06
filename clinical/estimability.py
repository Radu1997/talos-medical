"""Requirements report, not a dose calculator or a prognostic model.

Exact LOINC matches provide a deliberately incomplete inventory. Presence never
implies clinical adequacy; freshness and applicability depend on the protocol.
"""
from copy import deepcopy
import math

SOURCES = {
    "dosing": "https://www.fda.gov/about-fda/oncology-center-excellence/oncology-dosing-tool-kit",
    "pk": "https://www.fda.gov/regulatory-information/search-fda-guidance-documents/population-pharmacokinetics",
    "survival": "https://surveillance.cancer.gov/survival/measures.html",
    "outcomes": "https://docs.cbioportal.org/file-formats/",
}

# Examples of supported codes, not an exhaustive terminology mapping.
OBSERVATIONS = {
    "weight": {"29463-7"}, "height": {"8302-2"}, "body_surface_area": {"8277-6"},
    "creatinine": {"2160-0"}, "egfr": {"33914-3", "62238-1", "98979-8"},
    "neutrophils_absolute": {"751-8"}, "platelets": {"777-3"},
    "hemoglobin": {"718-7"}, "bilirubin_total": {"1975-2"},
    "heart_rate": {"8867-4"}, "respiratory_rate": {"9279-1"},
    "oxygen_saturation": {"2708-6", "59408-5"}, "systolic_bp": {"8480-6"},
    "diastolic_bp": {"8462-4"}, "temperature": {"8310-5"},
    "ast": {"1920-8"}, "alt": {"1742-6"}, "albumin": {"1751-7"},
}


def observation_inventory(bundle):
    inventory = {}
    for name, codes in OBSERVATIONS.items():
        matches = []
        for i, entry in enumerate(bundle.get("entry", [])):
            resource = entry.get("resource", {})
            if resource.get("resourceType") != "Observation":
                continue
            for suffix, part in [("", resource)] + [
                (f".component[{j}]", c) for j, c in enumerate(resource.get("component", []))]:
                if not any(c.get("system") == "http://loinc.org" and c.get("code") in codes
                           for c in part.get("code", {}).get("coding", [])):
                    continue
                quantity = part.get("valueQuantity", {})
                value = quantity.get("value")
                issues = []
                if part.get("dataAbsentReason") or resource.get("dataAbsentReason"):
                    issues.append("data_absent")
                if resource.get("status") not in {"final", "amended", "corrected"}:
                    issues.append("observation_not_final")
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    issues.append("missing_finite_numeric_value")
                if quantity.get("system") != "http://unitsofmeasure.org" or not quantity.get("code"):
                    issues.append("missing_ucum_unit")
                effective = resource.get("effectiveDateTime") or resource.get("effectivePeriod", {}).get("start")
                if not effective:
                    issues.append("missing_measurement_date")
                matches.append({"bundle_path": f"entry[{i}].resource{suffix}",
                                "quantity": deepcopy(quantity), "effective_date": effective,
                                "issues": issues,
                                "status": "needs_review" if issues else "present_unverified"})
        inventory[name] = {"status": "found_requires_review" if matches else "not_found_by_supported_codes",
                           "observations": matches}
    return inventory


def build_estimability_report(bundle, *, decision_date=None):
    """Expose required data and model contracts without inventing estimates."""
    from onkorag.clinical.medication_trace import medication_trace
    from onkorag.clinical.icu_observations import extract_icu_observations
    from datetime import date
    decision_date = decision_date or date.today().isoformat()
    return {
        "medication_trace": medication_trace(bundle),
        "icu_history": extract_icu_observations(bundle, decision_date),
        "schema_version": "onkorag.estimability/v1",
        "sources": dict(SOURCES),
        "patient_input_inventory": observation_inventory(bundle),
        "inventory_scope": "Exact supported LOINC codes only; no unit conversion, freshness, patient-linkage or clinical validation. Not found is not proof of absence.",
        "chemotherapy_dosing": {
            "status": "not_calculated", "dose": None,
            "reason": "No selected, versioned regimen-specific dosing protocol and validated calculation pathway supplied.",
            "required": [
                "Drug and combination regimen, indication, histology, stage, treatment line and intent; eligibility evidence with exact passage and date.",
                "Versioned drug label or protocol: dose basis (fixed, mg/kg, mg/m2 or target exposure), units, route, schedule, cycle and duration.",
                "Protocol-specific dated inputs: age, weight/height or BSA; renal function with method and units; bilirubin/AST/ALT; absolute neutrophils, platelets and hemoglobin as required.",
                "Previous doses, cumulative exposure, treatment response, graded toxicities, current medicines/interactions, allergies, performance status and comorbidities.",
                "Drug-specific requirements such as pharmacogenetics, cardiac assessment, pregnancy status, dose-hold/reduction rules and supportive care.",
                "Traceable calculation, input validity windows, unit checks and clinician/pharmacist review. Requirements must be selected for the actual regimen, not applied universally.",
            ],
            "output_contract": ["drug", "regimen_version", "dose_basis", "calculated_dose", "dose_unit", "route", "schedule", "cycle", "adjustments_with_reasons", "input_provenance", "source_passages", "review_status"],
        },
        "pharmacokinetics": {
            "status": "not_calculated", "exposure": None,
            "required": [
                "Drug-specific validated population PK/PBPK model, parameter units, covariate equations, residual and between-patient variability, and applicable population.",
                "Administration history including dose/time/route/infusion duration and model-required patient covariates; active metabolites when relevant.",
                "Timed measured concentrations for individual Bayesian parameter estimation when available; otherwise report population-conditional simulation uncertainty.",
                "Validated exposure-toxicity/efficacy relationship and target exposure for dose optimization; PK alone does not predict antitumor response.",
            ],
            "output_contract": ["model_revision", "concentration_time_curve", "auc", "cmax", "units", "prediction_interval", "covariates", "target_exposure_source", "validation_scope"],
            "note": "PK modeling is a separate pathway; it is not a prerequisite for every protocol-based dose calculation.",
        },
        "individual_survival": {
            "status": "not_estimated", "survival_probability": None,
            "reason": "No population-matched, validated individual prognostic model has been supplied to this pathway.",
            "inference_requirements": [
                "Explicit endpoint (e.g. overall survival), index/landmark date, prediction horizon and treatment scenario.",
                "Model-required covariates known at the prediction date: cancer subtype/histology, stage, biomarkers, age, performance status, comorbidities, prior treatment and response; missingness handled as validated.",
                "Frozen model with baseline survival or equivalent absolute-risk estimator, preprocessing and feature definitions, external validation, calibration and uncertainty method.",
            ],
            "model_development_requirements": [
                "Patient-linked observed follow-up times, events and censoring, endpoint definition and time origin; competing causes when the endpoint requires them.",
                "Predictors and treatment dates aligned before the prediction landmark; donor-disjoint splits across every derived record and timestamp.",
                "Assessment of censoring assumptions, temporal/external validation, time-dependent discrimination, Brier scores and calibration at each horizon.",
            ],
            "output_contract": ["endpoint", "landmark_date", "horizon_months", "survival_probability", "uncertainty_interval", "model_revision", "population_match", "missing_covariates", "calibration", "source_cohort"],
            "note": "The inference patient does not need a known future outcome. Cohort Kaplan-Meier statistics remain context, not an individual prediction. Treatment benefit requires a separate causal or randomized comparison.",
        },
        "preclinical_boundary": "Synthetic images, expression proxies and cell-line scores do not establish a patient dose or individual survival. DAWO outputs require verification of the released model's target and feature contract before use as response scores.",
    }


def report_text(report):
    lines = ["Chemotherapy dosing and individual survival requirements", ""]
    for key in ("chemotherapy_dosing", "pharmacokinetics", "individual_survival"):
        section = report[key]
        lines.extend([key.replace("_", " ").title(), "Status: " + section["status"]])
        if section.get("reason"):
            lines.append(section["reason"])
        for group in ("required", "inference_requirements", "model_development_requirements"):
            if group in section:
                lines.append(group.replace("_", " ").capitalize() + ":")
                lines.extend("- " + value for value in section[group])
        if section.get("note"):
            lines.append(section["note"])
        lines.append("")
    lines.append("Patient input inventory (unverified):")
    lines.extend(f"- {key}: {value['status']}" for key, value in report["patient_input_inventory"].items())
    lines.extend(["", report["inventory_scope"], "", "Sources:"] + list(report["sources"].values()))
    return "\n".join(lines) + "\n"
