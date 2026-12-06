"""Assemble the inputs and results of the covalent compound assessment."""
import math

def _clean_string(value, name):
    if not isinstance(value, str):
        raise ValueError(name + " must be a string")
    if value == "":
        raise ValueError(name + " must not be empty")
    if value != value.strip():
        raise ValueError(name + " must not have leading or trailing whitespace")
    return value

def _finite_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a finite number")
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return value

def _positive_finite_number(value, name):
    value = _finite_number(value, name)
    if value <= 0:
        raise ValueError(name + " must be greater than zero")
    return value

def _finite_non_negative_probability(value, name):
    value = _finite_number(value, name)
    if value < 0 or value > 1:
        raise ValueError(name + " must be between 0 and 1 inclusive")
    return value

def _deep_copy(value):
    if isinstance(value, dict):
        return {key: _deep_copy(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_deep_copy(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_deep_copy(item) for item in value)
    if isinstance(value, set):
        return {_deep_copy(item) for item in value}
    return value

def _validate_drug(drug):
    if not isinstance(drug, dict):
        raise ValueError("drug must be a dict")
    name = _clean_string(drug.get("name"), "drug.name")
    smiles = _clean_string(drug.get("smiles"), "drug.smiles")
    return {"name": name, "smiles": smiles}

def _validate_protein(protein):
    if not isinstance(protein, dict):
        raise ValueError("protein must be a dict")
    gene = _clean_string(protein.get("gene"), "protein.gene")
    variant = protein.get("variant")
    if not isinstance(variant, dict):
        raise ValueError("protein.variant must be a dict")
    hgvs = _clean_string(variant.get("hgvs"), "protein.variant.hgvs")
    position = variant.get("position")
    if isinstance(position, bool) or not isinstance(position, int):
        raise ValueError("protein.variant.position must be an int")
    if position <= 0:
        raise ValueError("protein.variant.position must be greater than 0")
    reference = variant.get("reference")
    alternate = variant.get("alternate")
    allowed = "ACDEFGHIKLMNPQRSTVWY"
    if (not isinstance(reference, str) or len(reference) != 1 or reference not in allowed):
        raise ValueError("protein.variant.reference must be a single uppercase residue character")
    if (not isinstance(alternate, str) or len(alternate) != 1 or alternate not in allowed):
        raise ValueError("protein.variant.alternate must be a single uppercase residue character")
    if reference == alternate:
        raise ValueError("protein.variant.reference and alternate must differ")
    return {"gene": gene, "variant": {"hgvs": hgvs, "position": position, "reference": reference, "alternate": alternate}}

def _validate_site(site):
    if not isinstance(site, dict):
        raise ValueError("site must be a dict")
    result = {}
    for key in ("variant_site_contacted", "variant_residue_match", "variant_site_reactive"):
        value = site.get(key)
        if value is not True and value is not False:
            raise ValueError("site." + key + " must be True or False")
        result[key] = value
    return result

def _validate_recognition(recognition):
    if recognition is None:
        return None
    if not isinstance(recognition, dict):
        raise ValueError("recognition must be a dict or None")
    if "probability_binary" not in recognition:
        raise ValueError("recognition.probability_binary is required")
    status = _clean_string(recognition.get("status"), "recognition.status")
    if status != "predicted":
        raise ValueError("recognition.status must be 'predicted'")
    log10_IC50_uM = _finite_number(recognition.get("log10_IC50_uM"), "recognition.log10_IC50_uM")
    probability_binary = recognition.get("probability_binary")
    if probability_binary is not None:
        probability_binary = _finite_non_negative_probability(probability_binary, "recognition.probability_binary")
    method = _clean_string(recognition.get("method"), "recognition.method")
    source = _clean_string(recognition.get("source"), "recognition.source")
    return {"status": status, "log10_IC50_uM": log10_IC50_uM, "probability_binary": probability_binary, "method": method, "source": source}

def _validate_kinetics(kinetics):
    if kinetics is None:
        return None
    if not isinstance(kinetics, dict):
        raise ValueError("kinetics must be a dict or None")
    status = _clean_string(kinetics.get("status"), "kinetics.status")
    if status != "measured" and status != "toy" and status != "physics":
        raise ValueError("kinetics.status must be 'measured', 'toy' or 'physics'")
    ki_M = _positive_finite_number(kinetics.get("ki_M"), "kinetics.ki_M")
    k_inact_s = _positive_finite_number(kinetics.get("k_inact_s"), "kinetics.k_inact_s")
    assay = _clean_string(kinetics.get("assay"), "kinetics.assay")
    source = _clean_string(kinetics.get("source"), "kinetics.source")
    return {"status": status, "ki_M": ki_M, "k_inact_s": k_inact_s, "assay": assay, "source": source}

def _validate_tissue(tissue):
    if tissue is None:
        return None
    if not isinstance(tissue, dict):
        raise ValueError("tissue must be a dict or None")
    status = tissue.get("status")
    if status != "modelled":
        raise ValueError("tissue.status must be 'modelled'")
    exposure_factor = tissue.get("exposure_factor")
    if isinstance(exposure_factor, bool) or not isinstance(exposure_factor, (int, float)):
        raise ValueError("tissue.exposure_factor must be a finite number")
    if not math.isfinite(exposure_factor):
        raise ValueError("tissue.exposure_factor must be finite")
    if exposure_factor <= 0 or exposure_factor > 1:
        raise ValueError("tissue.exposure_factor must be greater than 0 and at most 1")
    nominal_inhibitor_M = _positive_finite_number(tissue.get("nominal_inhibitor_M"), "tissue.nominal_inhibitor_M")
    local_inhibitor_M = _positive_finite_number(tissue.get("local_inhibitor_M"), "tissue.local_inhibitor_M")
    tissue_context = tissue.get("tissue_context")
    if not isinstance(tissue_context, dict):
        raise ValueError("tissue.tissue_context must be a dict")
    scope = _clean_string(tissue.get("scope"), "tissue.scope")
    return {
        "status": "modelled",
        "exposure_factor": exposure_factor,
        "nominal_inhibitor_M": nominal_inhibitor_M,
        "local_inhibitor_M": local_inhibitor_M,
        "tissue_context": _deep_copy(tissue_context),
        "scope": scope
    }

def build_covalent_stack(drug, protein, site, recognition, kinetics, tissue=None):
    drug_copy = _validate_drug(drug)
    protein_copy = _validate_protein(protein)
    site_copy = _validate_site(site)
    recognition_valid = _validate_recognition(recognition)
    kinetics_valid = _validate_kinetics(kinetics)
    tissue_valid = _validate_tissue(tissue)

    if recognition_valid is None:
        recognition_component = {"status": "not_computed", "reason": "No predicted recognition affinity is available."}
    else:
        recognition_component = recognition_valid

    if kinetics_valid is None:
        kinetics_component = {"status": "not_measured", "reason": "No measured K_I and k_inact pair is available."}
        kinetic_efficiency = {"status": "not_computable", "reason": "Measured K_I and k_inact are required for kinetic efficiency."}
    else:
        kinetics_component = kinetics_valid
        if kinetics_valid["status"] == "measured":
            kinetic_efficiency = {
                "status": "measured",
                "value": kinetics_valid["k_inact_s"] / kinetics_valid["ki_M"],
                "units": "M^-1 s^-1",
                "assay": kinetics_valid["assay"],
                "source": kinetics_valid["source"]
            }
        elif kinetics_valid["status"] == "toy":
            kinetic_efficiency = {
                "status": "illustrative",
                "value": kinetics_valid["k_inact_s"] / kinetics_valid["ki_M"],
                "units": "M^-1 s^-1",
                "assay": kinetics_valid["assay"],
                "source": kinetics_valid["source"],
                "scope": "explicit_toy_assumption"
            }
        else:
            kinetic_efficiency = {
                "status": "physics_derived",
                "value": kinetics_valid["k_inact_s"] / kinetics_valid["ki_M"],
                "units": "M^-1 s^-1",
                "assay": kinetics_valid["assay"],
                "source": kinetics_valid["source"],
                "scope": "physics_derived; not a measurement"
            }

    if tissue_valid is None:
        exposure = {"status": "not_modelled"}
    else:
        exposure = tissue_valid

    return {
        "schema": "onkorag.covalent_kinetic_stack.v1",
        "drug": drug_copy,
        "protein": protein_copy,
        "covalent_site": site_copy,
        "components": {
            "recognition": recognition_component,
            "kinetics": kinetics_component
        },
        "kinetic_efficiency": kinetic_efficiency,
        "exposure": exposure,
        "scope": "research_only; not clinical",
        "clinical_release": False
    }