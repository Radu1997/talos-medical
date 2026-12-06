"""Drug-drug interaction: reversible and time-dependent inhibition risk."""
import math


def _validate_positive_finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a finite positive number, not bool")
    number = float(value)
    if not math.isfinite(number) or number <= 0.0:
        raise ValueError(name + " must be finite and positive")
    return number


def reversible_inhibition(cmax_uM, ki_uM):
    cmax = _validate_positive_finite(cmax_uM, "cmax_uM")
    ki = _validate_positive_finite(ki_uM, "ki_uM")
    R = 1.0 + cmax / ki
    status = "likely" if R >= 1.02 else "unlikely"
    return {"R": R, "status": status, "method": "reversible_R_value"}


def time_dependent_inhibition(cmax_uM, ki_uM, kinact_per_h, kdeg_per_h=0.02):
    cmax = _validate_positive_finite(cmax_uM, "cmax_uM")
    ki = _validate_positive_finite(ki_uM, "ki_uM")
    kinact = _validate_positive_finite(kinact_per_h, "kinact_per_h")
    kdeg = _validate_positive_finite(kdeg_per_h, "kdeg_per_h")
    R2 = 1.0 + kinact * cmax / (kdeg * (ki + cmax))
    status = "likely" if R2 >= 1.25 else "unlikely"
    return {"R2": R2, "status": status, "method": "time_dependent_R2"}


def _validate_result_dict(result, key):
    if not isinstance(result, dict):
        raise ValueError("Result must be a dictionary")
    if key not in result:
        raise ValueError("Result missing key " + key)
    value = result[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Result value for " + key + " must be a number")
    if not math.isfinite(float(value)):
        raise ValueError("Result value for " + key + " must be finite")
    if "status" not in result or result["status"] not in ("likely", "unlikely"):
        raise ValueError("Invalid status in result")
    return result


def classify_interaction(reversible, time_dependent):
    rev = _validate_result_dict(reversible, "R")
    tdi = _validate_result_dict(time_dependent, "R2")
    rev_likely = rev["status"] == "likely"
    tdi_likely = tdi["status"] == "likely"
    if rev_likely or tdi_likely:
        decision = "likely"
        if rev_likely and tdi_likely:
            mechanism = "both"
        elif rev_likely:
            mechanism = "reversible"
        else:
            mechanism = "time_dependent"
    else:
        decision = "unlikely"
        mechanism = "none"
    return {"decision": decision, "mechanism": mechanism}


def interaction_summary(cmax_uM, ki_uM, kinact_per_h, kdeg_per_h=0.02):
    rev = reversible_inhibition(cmax_uM, ki_uM)
    tdi = time_dependent_inhibition(cmax_uM, ki_uM, kinact_per_h, kdeg_per_h)
    classification = classify_interaction(rev, tdi)
    return {
        "reversible": rev,
        "time_dependent": tdi,
        "decision": classification["decision"],
        "mechanism": classification["mechanism"],
    }
