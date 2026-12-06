"""Target presence and state gate for binding claims.

Combines IHC, RNA expression and proteomics into a per-gene state. A binding
value is actionable only when the target is confidently present; unknown,
absent, equivocal and discordant states block or downgrade the claim.
"""
IHC_MARKERS = {"ESR1": "ER_STATUS_BY_IHC", "PGR": "PR_STATUS_BY_IHC", "ERBB2": "IHC_HER2"}
RNA_ABSENT_TPM = 1.0
RNA_PRESENT_TPM = 10.0
PROTEOMICS_ABSENT_Z = -1.0
PROTEOMICS_PRESENT_Z = 0.0


def _clean(value):
    return isinstance(value, str) and value != "" and value.strip() == value


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a number")
    return float(value)


def normalize_ihc(value):
    if not isinstance(value, str):
        return "unknown"
    text = value.strip().lower()
    if text in ("positive", "pos", "3+", "strong"):
        return "positive"
    if text in ("negative", "neg", "0", "1+", "weak"):
        return "negative"
    if text in ("equivocal", "2+", "borderline"):
        return "equivocal"
    return "unknown"


def _rna_status(tpm):
    if tpm < RNA_ABSENT_TPM:
        return "absent"
    if tpm < RNA_PRESENT_TPM:
        return "low"
    return "present"


def _proteomics_status(zscore):
    if zscore < PROTEOMICS_ABSENT_Z:
        return "absent"
    if zscore < PROTEOMICS_PRESENT_Z:
        return "low"
    return "present"


def build_target_state(gene, evidence):
    """Return {gene, status, actionable, evidence, rationale, thresholds}."""
    if not _clean(gene):
        raise ValueError("gene must be a clean non-empty string")
    if evidence is None:
        evidence = {}
    if not isinstance(evidence, dict):
        raise ValueError("evidence must be a dict")

    statuses = {}
    copies = {}
    ihc = evidence.get("ihc")
    if ihc is not None:
        if not isinstance(ihc, dict):
            raise ValueError("evidence.ihc must be a dict")
        marker = ihc.get("marker")
        if not _clean(marker):
            raise ValueError("evidence.ihc.marker must be a clean string")
        ihc_status = normalize_ihc(ihc.get("value"))
        statuses["ihc"] = {"positive": "present", "negative": "absent",
                           "equivocal": "equivocal", "unknown": "unknown"}[ihc_status]
        copies["ihc"] = {"marker": marker, "value": ihc.get("value")}

    rna = evidence.get("rna")
    if rna is not None:
        if not isinstance(rna, dict):
            raise ValueError("evidence.rna must be a dict")
        tpm = _number(rna.get("tpm"), "evidence.rna.tpm")
        if tpm < 0:
            raise ValueError("evidence.rna.tpm must be non-negative")
        statuses["rna"] = _rna_status(tpm)
        copies["rna"] = {"tpm": tpm}

    proteomics = evidence.get("proteomics")
    if proteomics is not None:
        if not isinstance(proteomics, dict):
            raise ValueError("evidence.proteomics must be a dict")
        zscore = _number(proteomics.get("zscore"), "evidence.proteomics.zscore")
        statuses["proteomics"] = _proteomics_status(zscore)
        copies["proteomics"] = {"zscore": zscore}

    if not statuses:
        return {
            "gene": gene,
            "status": "unknown",
            "actionable": False,
            "evidence": {},
            "rationale": "no IHC, RNA or proteomics evidence for this target",
            "thresholds": {"rna_absent_tpm": RNA_ABSENT_TPM, "rna_present_tpm": RNA_PRESENT_TPM,
                           "proteomics_absent_z": PROTEOMICS_ABSENT_Z,
                           "proteomics_present_z": PROTEOMICS_PRESENT_Z},
            "scope": "research_only; presence gate, not a clinical measurement",
        }

    unique = set(statuses.values())
    if len(unique) == 1:
        status = unique.pop()
    elif "unknown" in unique and len(unique) == 2:
        status = next(value for value in unique if value != "unknown")
    else:
        status = "discordant"

    actionable = status == "present"
    rationale = "; ".join("%s=%s" % (key, value) for key, value in sorted(statuses.items()))
    return {
        "gene": gene,
        "status": status,
        "actionable": actionable,
        "evidence": copies,
        "rationale": rationale,
        "thresholds": {"rna_absent_tpm": RNA_ABSENT_TPM, "rna_present_tpm": RNA_PRESENT_TPM,
                       "proteomics_absent_z": PROTEOMICS_ABSENT_Z,
                       "proteomics_present_z": PROTEOMICS_PRESENT_Z},
        "scope": "research_only; presence gate, not a clinical measurement",
    }
