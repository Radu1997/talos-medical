"""Internal, FHIR-independent case model. Only pseudonymised, minimised data lives here."""
from __future__ import annotations

from dataclasses import dataclass, field

# oBDS Therapieart codes (Tumorkonferenz / Therapieempfehlung). Verify against your oBDS version.
THERAPY_CODES = ("OP", "ST", "CH", "IM", "ZS", "HO", "SZ", "AS", "WS", "WW", "SO")


def canon_label(codes) -> str:
    """Canonical string for a set of therapy codes, e.g. {'ST','CH'} -> 'CH+ST'."""
    cs = sorted({c for c in codes if c in THERAPY_CODES})
    return "+".join(cs) if cs else "NONE"


@dataclass(frozen=True)
class Variant:
    gene: str
    hgvs_c: str | None = None
    hgvs_p: str | None = None
    chrom: str | None = None
    pos: int | None = None
    ref: str | None = None
    alt: str | None = None
    vaf: float | None = None


@dataclass(frozen=True)
class ImagingRef:
    """Pointer to pixel data (PACS / WSI archive). Pixels are never copied into the case."""
    modality: str            # DICOM modality: MR, CT, PT, SM (slide microscopy)
    description: str | None  # e.g. "T1c", "FLAIR", "DTI", "WSI H&E"
    series_uid: str | None
    endpoint: str | None     # DICOMweb / WSI server URL


@dataclass
class PatientCase:
    pseudonym: str
    icd10: str | None = None
    icdo3_topography: str | None = None
    icdo3_morphology: str | None = None
    t: str | None = None
    n: str | None = None
    m: str | None = None
    uicc_stage: str | None = None
    grading: str | None = None
    age_at_dx: int | None = None
    biomarkers: dict[str, str] = field(default_factory=dict)
    variants: list[Variant] = field(default_factory=list)
    prior_therapies: list[str] = field(default_factory=list)
    patho_findings: dict[str, str] = field(default_factory=dict)
    imaging: list[ImagingRef] = field(default_factory=list)
    proteins: dict[str, float] = field(default_factory=dict)  # e.g. CPTAC log2 ratios
    measurements: dict[str, str] = field(default_factory=dict)  # identity-free coded Observation values
    # Repeated observations and coded components preserved as identity-free records.
    fhir_observations: list[dict[str, str]] = field(default_factory=list)
    # Supervision target: what the tumour board recommended (CarePlan Tumorkonferenz).
    # Never used as a feature.
    board_label: str | None = None

    @property
    def entity(self) -> str:
        return (self.icd10 or "UNK")[:3]
