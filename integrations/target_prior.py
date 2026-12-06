"""Resolve target presence from patient evidence, falling back to a population prior.

Patient evidence (IHC/RNA/proteomics) always wins. Without it, a curated
population prior informs the report but is never actionable: a prior is not
patient evidence.
"""
from onkorag.integrations.target_presence import build_target_state

PRIORS = {
    "TUBB": {
        "status": "prior_present",
        "tissue": "ubiquitous, high in proliferating cells",
        "rationale": "beta-tubulin is essential and broadly expressed; taxanes act on dynamic microtubules",
        "source": "https://www.proteinatlas.org/ENSG00000196230-TUBB",
    },
    "TOP2A": {
        "status": "prior_present",
        "tissue": "proliferation-linked, high in dividing tumour cells",
        "rationale": "topoisomerase II alpha is a proliferation marker and the anthracycline target",
        "source": "https://www.proteinatlas.org/ENSG00000131747-TOP2A",
    },
    "CYP19A1": {
        "status": "prior_low",
        "tissue": "adipose and stromal cells; low in tumour epithelium",
        "rationale": "aromatase acts mainly in the tumour microenvironment, so tumour-cell expression underestimates target presence",
        "source": "https://www.proteinatlas.org/ENSG00000137869-CYP19A1",
    },
}


def prior_state(gene):
    """Return a non-actionable population-prior state for a gene."""
    prior = PRIORS.get(gene)
    if prior is None:
        return {
            "gene": gene,
            "status": "unknown",
            "actionable": False,
            "evidence_type": "none",
            "rationale": "no patient evidence and no curated prior for this gene",
            "review_required": True,
        }
    return {
        "gene": gene,
        "status": prior["status"],
        "actionable": False,
        "evidence_type": "population_prior",
        "tissue": prior["tissue"],
        "rationale": prior["rationale"],
        "source": prior["source"],
        "review_required": True,
    }


def resolve_target_state(gene, patient_evidence=None):
    """Patient evidence wins; otherwise return the prior state."""
    if patient_evidence:
        state = build_target_state(gene, patient_evidence)
        state["evidence_type"] = "patient"
        state["review_required"] = not state["actionable"]
        return state
    return prior_state(gene)


def provider_note(gene):
    """Short note for reports about the evidence tier."""
    state = prior_state(gene)
    if state["status"] == "unknown":
        return "no evidence"
    return "%s (%s)" % (state["status"], state["evidence_type"])
