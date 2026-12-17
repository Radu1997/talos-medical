"""Patient MHC-II/CD4 helper interface.

No validated MHC-II predictor and no patient HLA-II typing are available in the
current workspace. This module preserves the interface and records the blocked
status rather than fabricating CD4 epitopes.
"""
from __future__ import annotations

PADRE = "AKFVAAWTLKAAA"


def assess_mhc_ii(hla_ii_alleles=None, candidate_peptides=None, predictor=None):
    if not hla_ii_alleles:
        return {"status": "unavailable", "reason": "no patient HLA-II typing",
                "patient_specific": False, "helper": {"name": "PADRE", "sequence": PADRE},
                "cd4_epitopes": []}
    if not candidate_peptides or predictor is None:
        return {"status": "unavailable", "reason": "no validated MHC-II predictor or candidate peptides",
                "patient_specific": False, "helper": {"name": "PADRE", "sequence": PADRE},
                "cd4_epitopes": []}
    predicted = predictor(hla_ii_alleles, candidate_peptides)
    return {"status": "provided_prediction", "patient_specific": True,
            "helper": {"name": "PADRE", "sequence": PADRE},
            "cd4_epitopes": predicted}
