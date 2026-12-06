"""Shared, identity-free FHIR-to-text feature representation for train and inference."""

from __future__ import annotations

import json

from onkorag.core.domain import PatientCase


def patient_parameters(case: PatientCase) -> dict[str, str]:
    """Flatten the same parsed clinical/genomic/pathology/protein data for both paths."""
    # New parser versions preserve repeated observations as full coded records;
    # retain the legacy map only for callers that construct PatientCase directly.
    out = (
        {}
        if case.fhir_observations
        else {f"Observation.{key}": str(value) for key, value in case.measurements.items()}
    )
    if case.icd10:
        out["Condition.diagnosis"] = case.icd10
    if case.icdo3_morphology:
        out["Patient.histology"] = case.icdo3_morphology
    for key, value in (
        ("T", case.t),
        ("N", case.n),
        ("M", case.m),
        ("stage", case.uicc_stage),
        ("grade", case.grading),
    ):
        if value:
            out[f"Patient.{key}"] = str(value)
    if case.age_at_dx is not None:
        out["Patient.age_at_diagnosis_years"] = f"{case.age_at_dx / 365.25:.3f} years"
    reported_age = next((v for k, v in case.measurements.items() if k.casefold() == "age_at_diagnosis"), None)
    if reported_age and "Patient.age_at_diagnosis_years" not in out:
        try:
            days = float(str(reported_age).split()[0])
            if 0 <= days <= 36525:
                out["Patient.age_at_diagnosis_years"] = f"{days / 365.25:.3f} years"
        except ValueError:
            pass
    for key, value in case.biomarkers.items():
        out[f"Biomarker.{key}"] = str(value)
    for key, value in case.patho_findings.items():
        out[f"Pathology.{key}"] = str(value)
    for variant in case.variants:
        descriptor = ":".join(
            str(x) for x in (variant.chrom, variant.pos, variant.ref, variant.alt) if x is not None
        )
        protein = variant.hgvs_p or variant.hgvs_c or ""
        out[f"Variant.{variant.gene}.{protein or descriptor or 'reported'}"] = ";".join(
            x for x in (protein, descriptor, f"VAF={variant.vaf}" if variant.vaf is not None else "") if x
        )
    for key, value in case.proteins.items():
        out[f"Protein.{key}"] = f"{value:g} normalized-rppa"
    for index, record in enumerate(case.fhir_observations):
        for key, value in sorted(record.items()):
            out[f"FHIR.Observation.{index}.{key}"] = str(value)
    for index, value in enumerate(case.prior_therapies):
        out[f"History.prior_therapy.{index}"] = str(value)
    for index, image in enumerate(case.imaging):
        out[f"Imaging.{index}.modality"] = image.modality
        if image.description:
            out[f"Imaging.{index}.description"] = image.description
    return out


def patient_parameter_chunks(
    parameters: dict[str, str], *, max_fields: int = 32, max_chars: int = 1000
) -> list[str]:
    """Window the complete typed feature map without flattening away resource labels."""
    fields = []
    for key, raw in parameters.items():
        key, value = str(key), str(raw)
        # Preserve unusually long coded text without relying on tokenizer truncation.
        value_budget = max(100, max_chars - len(key) - 40)
        parts = [value[i : i + value_budget] for i in range(0, len(value), value_budget)] or [""]
        fields.extend(
            (f"{key}.part{index + 1}" if len(parts) > 1 else key, part) for index, part in enumerate(parts)
        )
    fields.sort()
    chunks: list[str] = []
    current: dict[str, str] = {}
    for key, value in fields:
        candidate = {**current, key: value}
        encoded = json.dumps({"fields": candidate}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        if current and (len(candidate) > max_fields or len(encoded) > max_chars):
            chunks.append(
                json.dumps({"fields": current}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            )
            current = {key: value}
        else:
            current = candidate
        # Oversized single values get isolated, never silently truncated here.
        if len(json.dumps({"fields": current}, ensure_ascii=False)) > max_chars:
            chunks.append(
                json.dumps({"fields": current}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            )
            current = {}
    if current:
        chunks.append(
            json.dumps({"fields": current}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        )
    return chunks or ["{}"]


def patient_embedding_text(case: PatientCase) -> str:
    """Serialize identity-free FHIR features consistently for train and inference."""
    return json.dumps(patient_parameters(case), sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def patient_embedding_chunks(case: PatientCase) -> list[str]:
    """Compact semantic view; the complete map is carried by the structured branch."""
    return [patient_parameter_dense_text(patient_parameters(case))]


def patient_parameter_dense_text(parameters: dict[str, str], *, max_chars: int = 120) -> str:
    """Build one bounded semantic window while retaining the full map for structured encoding."""

    def priority(item):
        key = item[0]
        if key.startswith(("Condition.", "Patient.")):
            return 0
        if key.startswith(("Biomarker.", "Pathology.")):
            return 1
        if key.startswith("Variant."):
            return 2
        if key.startswith("FHIR.Observation.") and any(
            x in key.casefold() for x in ("stage", "gene", "value")
        ):
            return 2
        if key.startswith("Protein."):
            return 3
        if key.startswith("FHIR."):
            return 4
        if key.startswith(("History.", "Imaging.")):
            return 5
        return 6

    selected = {}
    for key, value in sorted(parameters.items(), key=lambda item: (priority(item), item[0])):
        candidate = {**selected, key: str(value)}
        text = json.dumps({"fields": candidate}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        if len(text) <= max_chars:
            selected = candidate
    return json.dumps(
        {
            "fields": selected,
            "structured_feature_count": len(parameters),
            "dense_view_truncated": len(selected) < len(parameters),
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
