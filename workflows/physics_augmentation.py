"""Guardrails for a molecular-physics augmentation of tumor trajectories."""
from __future__ import annotations

from collections import Counter

REQUIRED = (
    "patient_id", "visit_day", "burden_cm3", "regimen", "target",
    "affinity_log10_um", "exposure_auc", "source_record",
)


class PhysicsAugmentationUnavailable(ValueError):
    """Raised when the linked evidence needed for identification is absent."""


def validate_training_rows(rows):
    """Reject any fit that lacks same-patient physics, exposure and longitudinal burden."""
    if not rows:
        raise PhysicsAugmentationUnavailable("no linked physics/trajectory rows")
    missing = Counter()
    for row in rows:
        for field in REQUIRED:
            if row.get(field) in (None, ""):
                missing[field] += 1
    if missing:
        raise PhysicsAugmentationUnavailable("missing fields: " + ", ".join(sorted(missing)))
    patients = {row["patient_id"] for row in rows}
    by_patient = Counter(row["patient_id"] for row in rows)
    if len(patients) < 2 or any(count < 2 for count in by_patient.values()):
        raise PhysicsAugmentationUnavailable("need at least two visits per patient and two patients")
    if any(row["visit_day"] < 0 or row["burden_cm3"] < 0 for row in rows):
        raise PhysicsAugmentationUnavailable("negative time or burden")
    return {"patients": len(patients), "rows": len(rows),
            "regimens": sorted({row["regimen"] for row in rows}),
            "targets": sorted({row["target"] for row in rows})}


def readiness(*, boltz_cases, longitudinal_patients, cbioportal_dated_patients, linked_patients):
    """Summarise why the augmentation is or is not identifiable."""
    blockers = []
    if linked_patients < 2:
        blockers.append("no same-patient Boltz/exposure/FTV linkage")
    if cbioportal_dated_patients == 0:
        blockers.append("cBioPortal exports contain no dated longitudinal records")
    if not boltz_cases:
        blockers.append("no Boltz cases")
    if not longitudinal_patients:
        blockers.append("no longitudinal FTV patients")
    return {
        "clinical_release": False,
        "status": "blocked_unidentifiable" if blockers else "ready_for_linked_fit",
        "blockers": blockers,
        "counts": {"boltz_cases": boltz_cases, "longitudinal_patients": longitudinal_patients,
                   "cbioportal_dated_patients": cbioportal_dated_patients,
                   "linked_patients": linked_patients},
        "allowed_use": "Boltz affinity as a drug-level prior only after calibration against measured response",
        "forbidden": ["Boltz affinity as a patient response label",
                      "RNA expression as a substitute for exposure",
                      "fitting cBioPortal cross-sections as trajectories"],
    }
