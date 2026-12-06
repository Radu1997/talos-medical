"""cBioPortal public API: sample-level MSI (MANTIS) and TMB for TCGA PanCancer Atlas studies.

Joined to GDC by patient barcode (submitter_id, e.g. 'TCGA-AA-3511').
"""
from __future__ import annotations

import requests

API = "https://www.cbioportal.org/api"

PANCAN_STUDIES = {
    "TCGA-COAD": "coadread_tcga_pan_can_atlas_2018", "TCGA-READ": "coadread_tcga_pan_can_atlas_2018",
    "TCGA-LUAD": "luad_tcga_pan_can_atlas_2018", "TCGA-LUSC": "lusc_tcga_pan_can_atlas_2018",
    "TCGA-BRCA": "brca_tcga_pan_can_atlas_2018", "TCGA-GBM": "gbm_tcga_pan_can_atlas_2018",
}
ATTRS = {"MSI_SCORE_MANTIS", "TMB_NONSYNONYMOUS"}
MANTIS_MSI_H = 0.4  # threshold used in the MANTIS paper (Kautto et al. 2017)


def fetch_sample_attributes(study_id: str, session: requests.Session | None = None,
                            timeout: float = 120.0) -> dict[str, dict[str, str]]:
    s = session or requests.Session()
    r = s.get(f"{API}/studies/{study_id}/clinical-data",
              params={"clinicalDataType": "SAMPLE", "projection": "SUMMARY"}, timeout=timeout)
    r.raise_for_status()
    out: dict[str, dict[str, str]] = {}
    for row in r.json():
        if row.get("clinicalAttributeId") in ATTRS:
            out.setdefault(row["patientId"], {})[row["clinicalAttributeId"]] = row["value"]
    return out


def fetch_patient_clinical_attributes(study_id: str, session: requests.Session | None = None,
                                      timeout: float = 120.0) -> dict[str, dict[str, str]]:
    """Fetch public patient-level clinical attributes indexed by TCGA submitter ID.

    cBioPortal's clinical-data endpoint returns the study's public patient attributes;
    callers should retain only the cases they explicitly need.
    """
    s = session or requests.Session()
    r = s.get(f"{API}/studies/{study_id}/clinical-data",
              params={"clinicalDataType": "PATIENT", "projection": "SUMMARY"},
              timeout=timeout)
    r.raise_for_status()
    out: dict[str, dict[str, str]] = {}
    for row in r.json():
        patient_id = row.get("patientId")
        attr_id = row.get("clinicalAttributeId")
        value = row.get("value")
        if patient_id and attr_id and value not in (None, ""):
            out.setdefault(patient_id, {})[attr_id] = str(value)
    return out


def to_biomarkers(attrs: dict[str, str]) -> dict[str, str]:
    bm = {}
    if "MSI_SCORE_MANTIS" in attrs:
        try:
            bm["MSI"] = "MSI-H" if float(attrs["MSI_SCORE_MANTIS"]) > MANTIS_MSI_H else "MSS"
        except ValueError:
            pass
    if "TMB_NONSYNONYMOUS" in attrs:
        bm["TMB"] = attrs["TMB_NONSYNONYMOUS"]
    return bm
