"""MII FHIR Bundle (oBDS / MTB / Pathologie) -> PatientCase.

Data minimisation happens here: only whitelisted fields are copied. Names, addresses,
identifiers and absolute dates never reach PatientCase.
"""

from __future__ import annotations

from datetime import date

from onkorag.core.domain import THERAPY_CODES, ImagingRef, PatientCase, Variant, canon_label
from onkorag.fhir.profiles import ICD10_SYSTEM_SUFFIX, ICDO3_SYSTEM_SUFFIX, LOINC, role_of


def _codes(cc: dict | None) -> list[tuple[str, str]]:
    if not cc:
        return []
    return [(c.get("system", ""), c.get("code", "")) for c in cc.get("coding", [])]


def _first_code(cc: dict | None, system_suffix: str | tuple[str, ...] | None = None) -> str | None:
    for sys, code in _codes(cc):
        if system_suffix is None or sys.lower().endswith(system_suffix):
            return code
    return None


def _value_str(obs: dict) -> str | None:
    if "valueCodeableConcept" in obs:
        return _first_code(obs["valueCodeableConcept"])
    if "valueQuantity" in obs:
        return str(obs["valueQuantity"].get("value"))
    for k in ("valueString", "valueBoolean", "valueInteger"):
        if k in obs:
            return str(obs[k])
    return None


def _component(obs: dict, loinc: str) -> dict | None:
    for comp in obs.get("component", []):
        if any(code == loinc for _, code in _codes(comp.get("code"))):
            return comp
    return None


def _parse_date(s: str | None) -> date | None:
    return date.fromisoformat(s[:10]) if s else None


def _therapy_code(res: dict, default: str) -> str:
    cat = res.get("category")
    ccs = [res.get("code")] + (cat if isinstance(cat, list) else [cat])
    for cc in ccs:
        for _, code in _codes(cc):
            if code in THERAPY_CODES:
                return code
    return default


def _performed(res: dict) -> date | None:
    for k in ("performedDateTime", "effectiveDateTime"):
        if res.get(k):
            return _parse_date(res[k])
    for k in ("performedPeriod", "effectivePeriod"):
        if res.get(k, {}).get("start"):
            return _parse_date(res[k]["start"])
    return None


def parse_bundle(bundle: dict, pseudonym: str, index_date: date | None = None) -> PatientCase:
    """Pure function: Bundle dict + externally computed pseudonym -> PatientCase.

    index_date = decision time. Therapies performed on/after it are outcomes, not features
    (prevents temporal leakage). Defaults to the Tumorkonferenz CarePlan's `created` date.
    """
    case = PatientCase(pseudonym=pseudonym)
    birth: date | None = None
    dx_date: date | None = None
    if index_date is None:
        for entry in bundle.get("entry", []):
            res = entry.get("resource", {})
            if role_of(res) == "tumor_board" and res.get("created"):
                index_date = _parse_date(res["created"])

    for entry in bundle.get("entry", []):
        res = entry.get("resource", {})
        rtype = res.get("resourceType")
        role = role_of(res)

        if rtype == "Observation":
            observation_name = _first_code(res.get("code")) or res.get("code", {}).get("text")
            observation_value = _value_str(res)
            quantity = res.get("valueQuantity", {})
            unit = quantity.get("code") or quantity.get("unit") if isinstance(quantity, dict) else None
            fact = {"resource_type": "Observation", "status": str(res.get("status", "unknown"))}
            if observation_name:
                fact["code"] = str(observation_name)
            if observation_value is not None:
                fact["value"] = str(observation_value)
            if unit:
                fact["unit"] = str(unit)
            effective = res.get("effectiveDateTime") or res.get("issued")
            if effective and index_date is not None:
                try:
                    fact["days_from_decision"] = str((_parse_date(effective) - index_date).days)
                except (TypeError, ValueError):
                    pass
            for component in res.get("component", []):
                component_name = _first_code(component.get("code")) or component.get("code", {}).get("text")
                component_value = _value_str(component)
                if component_name and component_value is not None:
                    fact[f"component.{component_name}"] = str(component_value)
                    component_quantity = component.get("valueQuantity", {})
                    component_unit = (
                        component_quantity.get("code") or component_quantity.get("unit")
                        if isinstance(component_quantity, dict)
                        else None
                    )
                    if component_unit:
                        fact[f"component.{component_name}.unit"] = str(component_unit)
            if len(fact) > 2:
                case.fhir_observations.append(fact)
            if observation_name and observation_value is not None:
                case.measurements[str(observation_name)] = str(observation_value) + (
                    f" {unit}" if unit else ""
                )

        if rtype == "Patient":
            birth = _parse_date(res.get("birthDate"))

        elif role == "primary_tumor" or (rtype == "Condition" and case.icd10 is None):
            case.icd10 = _first_code(res.get("code"), ICD10_SYSTEM_SUFFIX) or case.icd10
            for bs in res.get("bodySite", []):
                case.icdo3_topography = _first_code(bs, ICDO3_SYSTEM_SUFFIX) or case.icdo3_topography
            dx_date = _parse_date(res.get("onsetDateTime") or res.get("recordedDate")) or dx_date

        elif role == "tnm":
            case.uicc_stage = _value_str(res)
            for axis, keys in (("t", ("pT", "cT")), ("n", ("pN", "cN")), ("m", ("pM", "cM"))):
                for k in keys:  # pathological preferred over clinical
                    comp = _component(res, LOINC[k])
                    if comp is not None:
                        setattr(case, axis, _first_code(comp.get("valueCodeableConcept")))
                        break

        elif role == "grading":
            case.grading = _value_str(res)

        elif role == "histology":
            case.icdo3_morphology = _value_str(res)

        elif role in ("therapy_op", "therapy_st", "therapy_sys"):
            when = _performed(res)
            if index_date is not None and (when is None or when >= index_date):
                continue  # undated or post-decision therapy: never a feature
            default = {"therapy_op": "OP", "therapy_st": "ST", "therapy_sys": "CH"}[role]
            case.prior_therapies.append(_therapy_code(res, default))

        elif role == "tumor_board":
            codes = []
            for act in res.get("activity", []):
                codes += [c for _, c in _codes(act.get("detail", {}).get("code"))]
            if codes:
                case.board_label = canon_label(codes)

        elif role == "variant" or (
            rtype == "Observation" and any(c == LOINC["variant"] for _, c in _codes(res.get("code")))
        ):

            def comp_val(k):
                comp = _component(res, LOINC[k])
                if comp is None:
                    return None
                return _value_str(comp)

            gene = comp_val("gene")
            if gene:
                vaf = comp_val("vaf")
                pos = comp_val("start")
                case.variants.append(
                    Variant(
                        gene=gene,
                        hgvs_c=comp_val("hgvs_c"),
                        hgvs_p=comp_val("hgvs_p"),
                        chrom=comp_val("chrom"),
                        pos=int(float(pos)) if pos else None,
                        ref=comp_val("ref"),
                        alt=comp_val("alt"),
                        vaf=float(vaf) if vaf else None,
                    )
                )

        elif role == "biomarker":
            name = _first_code(res.get("code")) or "biomarker"
            val = _value_str(res)
            if val is not None:
                case.biomarkers[name] = val

        elif role == "patho_finding":
            name = _first_code(res.get("code")) or "finding"
            val = _value_str(res)
            if val is not None:
                case.patho_findings[name] = val

        elif role == "protein":
            name = _first_code(res.get("code"))
            val = res.get("valueQuantity", {}).get("value")
            if name and val is not None:
                case.proteins[name] = float(val)

        elif rtype == "ImagingStudy":
            for s in res.get("series", []):
                case.imaging.append(
                    ImagingRef(
                        modality=s.get("modality", {}).get("code", "OT"),
                        description=s.get("description"),
                        series_uid=s.get("uid"),
                        endpoint=next((e.get("reference") for e in res.get("endpoint", [])), None),
                    )
                )

    if birth and dx_date:
        case.age_at_dx = dx_date.year - birth.year - ((dx_date.month, dx_date.day) < (birth.month, birth.day))
    from onkorag.fhir.clinical_consistency import normalized_tnm

    for axis, val in normalized_tnm(bundle).items():
        if val is not None and getattr(case, axis) is None:
            setattr(case, axis, val)
    return case
