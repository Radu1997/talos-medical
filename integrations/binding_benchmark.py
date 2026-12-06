"""Build the evidence record used to benchmark binding estimates."""
import math
import re
from datetime import date

MEASUREMENT_TYPES = ("IC50", "Ki", "Kd")
UNITS = ("nM", "uM", "M")
CONTEXT_FIELDS = ("case_id", "target_id", "drug_id", "decision_date", "input_hash")


def _clean(value):
    return isinstance(value, str) and value != "" and value.strip() == value


def _clean_upper_alnum(value):
    return _clean(value) and re.fullmatch(r"[A-Z0-9]+", value) is not None


def _is_int_gt_zero(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _is_int_ge_zero(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_finite_gt_zero(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 and math.isfinite(value)


def _has_exact_keys(value, expected):
    if not isinstance(value, dict):
        return False
    if len(value) != len(expected):
        return False
    for key in expected:
        if key not in value:
            return False
    for key in value:
        if key not in expected:
            return False
    return True


def _must_clean(value, label):
    if not _clean(value):
        raise ValueError(label + " must be a clean non-empty string")


def _validate_context(context):
    if not _has_exact_keys(context, CONTEXT_FIELDS):
        raise ValueError("context must have exactly case_id, target_id, drug_id, decision_date, input_hash")
    for key in CONTEXT_FIELDS:
        _must_clean(context[key], "context." + key)
    decision_date = context["decision_date"]
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", decision_date) is None:
        raise ValueError("context.decision_date must match YYYY-MM-DD")
    try:
        date.fromisoformat(decision_date)
    except ValueError:
        raise ValueError("context.decision_date must be a valid calendar date")
    if re.fullmatch(r"[0-9a-f]{64}", context["input_hash"]) is None:
        raise ValueError("context.input_hash must be 64 hexadecimal digits")


def _validate_subject(subject, context):
    if not isinstance(subject, dict):
        raise ValueError("subject must be a dict")
    case_id = context["case_id"]
    if "case_id" not in subject or subject["case_id"] != case_id:
        raise ValueError("subject.case_id must equal context.case_id")
    target_id = context["target_id"]
    if "gene" not in subject or subject["gene"] != target_id:
        raise ValueError("subject.gene must equal context.target_id")
    if "uniprot" not in subject:
        raise ValueError("subject.uniprot is required")
    _must_clean(subject["uniprot"], "subject.uniprot")
    if "variant" not in subject or not isinstance(subject["variant"], dict):
        raise ValueError("subject.variant must be a dict")
    variant = subject["variant"]
    if "position" not in variant or not _is_int_gt_zero(variant["position"]):
        raise ValueError("subject.variant.position must be a positive integer")
    if "hgvs" not in variant or not _clean(variant["hgvs"]) or not variant["hgvs"].startswith("p."):
        raise ValueError("subject.variant.hgvs must be a clean string starting with 'p.'")
    if "token" not in variant or not _clean_upper_alnum(variant["token"]):
        raise ValueError("subject.variant.token must be a clean uppercase alphanumeric string")


def _validate_measurement(measurement):
    if not isinstance(measurement, dict):
        raise ValueError("measurement must be a dict")
    if "activity_id" not in measurement:
        raise ValueError("measurement.activity_id is required")
    activity_id = measurement["activity_id"]
    if isinstance(activity_id, bool) or not (isinstance(activity_id, int) or (isinstance(activity_id, str) and activity_id != "")):
        raise ValueError("measurement.activity_id must be an int or non-empty string")
    if "type" not in measurement or measurement["type"] not in MEASUREMENT_TYPES:
        raise ValueError("measurement.type must be one of IC50, Ki, Kd")
    if "value" not in measurement or not _is_finite_gt_zero(measurement["value"]):
        raise ValueError("measurement.value must be a finite number greater than zero")
    if "units" not in measurement or measurement["units"] not in UNITS:
        raise ValueError("measurement.units must be nM, uM, or M")
    if "relation" not in measurement or measurement["relation"] != "=":
        raise ValueError("measurement.relation must be '='")
    if "value_nM" not in measurement or not _is_finite_gt_zero(measurement["value_nM"]):
        raise ValueError("measurement.value_nM must be a finite number greater than zero")
    for key in ("assay_chembl_id", "assay_description", "document_chembl_id", "target_chembl_id"):
        if key not in measurement:
            raise ValueError("measurement." + key + " is required")
        _must_clean(measurement[key], "measurement." + key)
    if "source_url" not in measurement:
        raise ValueError("measurement.source_url is required")
    source_url = measurement["source_url"]
    _must_clean(source_url, "measurement.source_url")
    if not source_url.startswith("https://"):
        raise ValueError("measurement.source_url must start with https://")


def _validate_complex(complex_record):
    if not isinstance(complex_record, dict):
        raise ValueError("complex_record must be a dict")
    for key in ("pdb_id", "pdb_path", "ligand", "ligand_atoms", "variant_in_model", "chain", "residue_start", "residue_end"):
        if key not in complex_record:
            raise ValueError("complex_record." + key + " is required")
    pdb_id = complex_record["pdb_id"]
    if not _clean(pdb_id) or re.fullmatch(r"[0-9][A-Z0-9]{3}", pdb_id) is None:
        raise ValueError("complex_record.pdb_id must match [0-9][A-Z0-9]{3}")
    _must_clean(complex_record["pdb_path"], "complex_record.pdb_path")
    if not isinstance(complex_record["ligand"], dict):
        raise ValueError("complex_record.ligand must be a dict")
    ligand = complex_record["ligand"]
    for key in ("code", "name", "formula"):
        if key not in ligand:
            raise ValueError("complex_record.ligand." + key + " is required")
        _must_clean(ligand[key], "complex_record.ligand." + key)
    if not _is_int_gt_zero(complex_record["ligand_atoms"]):
        raise ValueError("complex_record.ligand_atoms must be a positive integer")
    if not isinstance(complex_record["variant_in_model"], bool):
        raise ValueError("complex_record.variant_in_model must be exactly True or False")
    _must_clean(complex_record["chain"], "complex_record.chain")
    if not _is_int_ge_zero(complex_record["residue_start"]) or not _is_int_gt_zero(complex_record["residue_end"]):
        raise ValueError("complex_record.residue_start must be a non-negative integer and residue_end a positive integer")
    if complex_record["residue_start"] > complex_record["residue_end"]:
        raise ValueError("complex_record.residue_start must be less than or equal to residue_end")


def build_binding_record(measurement, complex_record, subject, context):
    """Return a measured binding dict or raise ValueError.

    measurement    : {activity_id, type, value, units, relation, value_nM,
                      assay_chembl_id, assay_description, document_chembl_id,
                      target_chembl_id, source_url}
    complex_record : {pdb_id, pdb_path, ligand{code, name, formula},
                      chain, residue_start, residue_end, variant_in_model,
                      ligand_atoms}
    subject        : {case_id, gene, uniprot, variant{position, hgvs, token}}
    context        : {case_id, target_id, drug_id, decision_date, input_hash}
    """
    _validate_context(context)
    _validate_subject(subject, context)
    _validate_measurement(measurement)
    _validate_complex(complex_record)
    token = subject["variant"]["token"]
    assay_description = measurement["assay_description"]
    variant_matched = token.lower() in assay_description.lower()
    case_specific = variant_matched
    activity_id = str(measurement["activity_id"])
    ligand = complex_record["ligand"]
    return {
        "status": "measured",
        "value": measurement["value"],
        "units": measurement["units"],
        "value_nM": measurement["value_nM"],
        "type": measurement["type"],
        "relation": measurement["relation"],
        "assay_chembl_id": measurement["assay_chembl_id"],
        "assay_description": assay_description,
        "document_chembl_id": measurement["document_chembl_id"],
        "target_chembl_id": measurement["target_chembl_id"],
        "activity_id": activity_id,
        "source_url": measurement["source_url"],
        "pdb_id": complex_record["pdb_id"],
        "pdb_path": complex_record["pdb_path"],
        "ligand_code": ligand["code"],
        "ligand_name": ligand["name"],
        "ligand_formula": ligand["formula"],
        "variant_matched": variant_matched,
        "case_specific": case_specific,
        "variant_in_model": complex_record["variant_in_model"],
        "scope": "reference_measurement_only",
        "provenance": "chembl:" + measurement["assay_chembl_id"] + "|" + activity_id + "|pdb:" + complex_record["pdb_id"],
    }
