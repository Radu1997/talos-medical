"""GDC case JSON (+ mutations, slides, cBioPortal MSI/TMB, CPTAC proteins) -> MII-shaped FHIR Bundle.

Times: GDC gives days relative to diagnosis. Absolute dates are a SYNTHETIC anchor
(1 July of year_of_diagnosis, else 2000); only differences between dates are meaningful.

Label: there is no tumour-board recommendation in TCGA/CPTAC. The label is the set of
first-line therapies actually RECEIVED within `window_days` of diagnosis. It is NOT written
into the Bundle as a Tumorkonferenz CarePlan, because no such board decision exists.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from onkorag.core.domain import canon_label
from onkorag.fhir.profiles import LOINC, MTB, ONKO, ONKORAG

ICD10_WHO = "http://hl7.org/fhir/sid/icd-10"
ICDO3 = "urn:oid:2.16.840.1.113883.6.43.1"
LNC = "http://loinc.org"
OBDS = "urn:onkorag:obds-therapieart"
BM = "urn:onkorag:biomarker"
HGNC = "http://www.genenames.org"
HGVS = "http://varnomen.hgvs.org"
GDC_DATA = "https://api.gdc.cancer.gov/data/"

MISSING = {None, "", "not reported", "unknown", "not applicable", "not allowed to collect", "--"}

TYPE_RULES = [  # (substring of GDC treatment_type, oBDS code); first match wins
    ("radiation", "ST"),
    ("brachy", "ST"),
    ("surgery", "OP"),
    ("stem cell", "SZ"),
    ("immuno", "IM"),
    ("hormone", "HO"),
    ("targeted", "ZS"),
    ("chemo", "CH"),
]
AGENT_RULES = [  # (agent substring, code). Coarse on purpose; extend with ATC if needed.
    ("mab", None),  # resolved below: checkpoint -> IM, others -> ZS
    ("tamoxifen", "HO"),
    ("letrozole", "HO"),
    ("anastrozole", "HO"),
    ("exemestane", "HO"),
    ("fulvestrant", "HO"),
    ("goserelin", "HO"),
    ("leuprolide", "HO"),
    ("tinib", "ZS"),
    ("ciclib", "ZS"),
    ("parib", "ZS"),
    ("rafenib", "ZS"),
]
CHECKPOINT = (
    "pembrolizumab",
    "nivolumab",
    "atezolizumab",
    "durvalumab",
    "ipilimumab",
    "avelumab",
    "cemiplimab",
    "dostarlimab",
)


def _missing(x) -> bool:
    return x is None or (isinstance(x, str) and x.strip().lower() in MISSING)


def _cc(system, code, text=None):
    d = {"coding": [{"system": system, "code": code}]}
    if text:
        d["text"] = text
    return d


def agent_code(agent: str) -> str | None:
    a = agent.lower()
    if any(c in a for c in CHECKPOINT):
        return "IM"
    for sub, code in AGENT_RULES:
        if sub in a:
            return code or "ZS"
    if any(
        x in a
        for x in (
            "docetaxel",
            "paclitaxel",
            "carboplatin",
            "cisplatin",
            "doxorubicin",
            "cyclophosphamide",
            "capecitabine",
        )
    ):
        return "CH"
    return None  # Unknown drug class is not evidence of chemotherapy.


def therapy_code(t: dict) -> tuple[str | None, bool]:
    """Returns (oBDS code, is_explicit). NOS pharmaceutical without agent -> ('CH', False)."""
    ttype = (t.get("treatment_type") or "").lower()
    for sub, code in TYPE_RULES:
        if sub in ttype:
            return code, True
    if "pharmaceutical" in ttype:
        agents = t.get("therapeutic_agents")
        if not _missing(agents):
            code = agent_code(agents)
            return code, code is not None
        return None, False
    return None, False


@dataclass
class Label:
    label: str | None  # e.g. 'CH+ST'; None = unknown (missing != no treatment)
    quality: str  # 'explicit' | 'nos' | 'unknown'
    n_treatments: int


def derive_label(dx: dict, window_days: int = 180) -> Label:
    codes, explicit, n = set(), True, 0
    for t in dx.get("treatments", []) or []:
        if (t.get("treatment_or_therapy") or "").lower() != "yes":
            continue
        start = t.get("days_to_treatment_start")
        if start is not None and start > window_days:
            continue
        code, ex = therapy_code(t)
        if code is None:
            continue
        codes.add(code)
        explicit &= ex
        n += 1
    if not codes:
        return Label(None, "unknown", 0)
    return Label(canon_label(codes), "explicit" if explicit else "nos", n)


def primary_diagnosis(case: dict) -> dict:
    dxs = case.get("diagnoses", []) or [{}]
    for d in dxs:
        if (d.get("classification_of_tumor") or "").lower() == "primary":
            return d
    return dxs[0]


def _stage(s: str | None) -> str | None:
    if _missing(s):
        return None
    return s.replace("Stage ", "").strip()


def _molecular_biomarkers(case: dict) -> dict[str, str]:
    res: dict[str, set[str]] = {}
    for fu in case.get("follow_ups", []) or []:
        for mt in fu.get("molecular_tests", []) or []:
            gene, result = mt.get("gene_symbol"), (mt.get("test_result") or "").lower()
            if gene in ("ESR1", "PGR"):
                res.setdefault("HR", set()).add(result)
            elif gene == "ERBB2":
                res.setdefault("HER2", set()).add(result)
    out = {}
    for k, vals in res.items():
        if "positive" in vals:
            out[k] = "positive"
        elif "negative" in vals:
            out[k] = "negative"
    return out


def _obs(profile: str, code, **kw) -> dict:
    return {
        "resourceType": "Observation",
        "meta": {"profile": [profile]},
        "status": "final",
        "code": code,
        **kw,
    }


def to_bundle(
    case: dict,
    mutations: list[dict] | None = None,
    slides: list[dict] | None = None,
    extra_biomarkers: dict[str, str] | None = None,
    proteins: dict[str, float] | None = None,
) -> tuple[dict, date]:
    """Returns (bundle, index_date). index_date = diagnosis date (decision time for the label)."""
    pid = case["submitter_id"]
    dx = primary_diagnosis(case)
    demo = case.get("demographic", {}) or {}
    year = dx.get("year_of_diagnosis")
    dx_date = date(int(year) if year else 2000, 7, 1)
    ref = {"reference": f"Patient/{pid}"}
    entries: list[dict] = []

    pat = {
        "resourceType": "Patient",
        "id": pid,
        "meta": {
            "tag": [{"system": "urn:onkorag:source", "code": case.get("project", {}).get("project_id")}]
        },
    }
    if not _missing(demo.get("gender")):
        pat["gender"] = demo["gender"].lower()
    if dx.get("age_at_diagnosis") is not None:
        pat["birthDate"] = (dx_date - timedelta(days=int(dx["age_at_diagnosis"]))).isoformat()
    if demo.get("days_to_death") is not None:
        pat["deceasedDateTime"] = (dx_date + timedelta(days=int(demo["days_to_death"]))).isoformat()
    entries.append(pat)

    cond = {
        "resourceType": "Condition",
        "meta": {"profile": [ONKO + "mii-pr-onko-diagnose-primaertumor"]},
        "subject": ref,
        "onsetDateTime": dx_date.isoformat(),
        "code": _cc(ICD10_WHO, dx.get("icd_10_code"), dx.get("primary_diagnosis")),
    }
    if not _missing(dx.get("tissue_or_organ_of_origin")):
        cond["bodySite"] = [{"text": dx["tissue_or_organ_of_origin"]}]
    if not _missing(dx.get("icd_10_code")):
        entries.append(cond)

    if not _missing(dx.get("morphology")):
        entries.append(
            _obs(
                ONKO + "mii-pr-onko-histologie-icdo3",
                _cc(LNC, "59847-4"),
                subject=ref,
                valueCodeableConcept=_cc(ICDO3, dx["morphology"]),
            )
        )

    path_stage, clin_stage = _stage(dx.get("ajcc_pathologic_stage")), _stage(dx.get("ajcc_clinical_stage"))
    comps = []
    for axis in ("t", "n", "m"):
        for kind, key in (("p", f"ajcc_pathologic_{axis}"), ("c", f"ajcc_clinical_{axis}")):
            if not _missing(dx.get(key)):
                comps.append(
                    {
                        "code": _cc(LNC, LOINC[f"{kind}{axis.upper()}"]),
                        "valueCodeableConcept": _cc("urn:ajcc", dx[key]),
                    }
                )
                break
    if path_stage or clin_stage or comps:
        tnm = _obs(ONKO + "mii-pr-onko-tnm-klassifikation", _cc(LNC, "21908-9"), subject=ref, component=comps)
        if path_stage or clin_stage:
            tnm["valueCodeableConcept"] = _cc("urn:uicc", path_stage or clin_stage)
        entries.append(tnm)

    if not _missing(dx.get("tumor_grade")):
        entries.append(
            _obs(
                ONKO + "mii-pr-onko-grading",
                _cc(LNC, "33732-9"),
                subject=ref,
                valueCodeableConcept=_cc("urn:grading", dx["tumor_grade"]),
            )
        )

    bms = {**_molecular_biomarkers(case), **(extra_biomarkers or {})}
    for k, v in bms.items():
        entries.append(
            _obs(
                MTB + "mii-pr-mtb-molekularer-biomarker",
                _cc(BM, k),
                subject=ref,
                valueCodeableConcept=_cc(BM, v),
            )
        )

    seen = set()
    for m in mutations or []:
        ssm = m.get("ssm", {})
        if ssm.get("ssm_id") in seen:
            continue
        tx = next(
            (t for t in ssm.get("consequence", []) if t.get("transcript", {}).get("is_canonical")), None
        )
        if tx is None:
            continue
        t = tx["transcript"]
        seen.add(ssm.get("ssm_id"))
        comps = [{"code": _cc(LNC, LOINC["gene"]), "valueCodeableConcept": _cc(HGNC, t["gene"]["symbol"])}]
        if t.get("aa_change"):
            comps.append(
                {"code": _cc(LNC, LOINC["hgvs_p"]), "valueCodeableConcept": _cc(HGVS, "p." + t["aa_change"])}
            )
        for k, f in (("chrom", "chromosome"), ("ref", "reference_allele"), ("alt", "tumor_allele")):
            if ssm.get(f):
                comps.append({"code": _cc(LNC, LOINC[k]), "valueString": str(ssm[f])})
        if ssm.get("start_position") is not None:
            comps.append({"code": _cc(LNC, LOINC["start"]), "valueInteger": int(ssm["start_position"])})
        entries.append(
            _obs(
                MTB + "mii-pr-mtb-variante",
                _cc(LNC, LOINC["variant"]),
                subject=ref,
                component=comps,
                note=[{"text": t.get("consequence_type", "")}],
            )
        )

    for t in dx.get("treatments", []) or []:
        if (t.get("treatment_or_therapy") or "").lower() != "yes":
            continue
        code, _ = therapy_code(t)
        if code is None:
            continue
        prof = {"OP": "mii-pr-onko-operation", "ST": "mii-pr-onko-strahlentherapie"}.get(
            code, "mii-pr-onko-systemische-therapie"
        )
        proc = {
            "resourceType": "Procedure",
            "meta": {"profile": [ONKO + prof]},
            "status": "completed",
            "subject": ref,
            "code": _cc(OBDS, code, t.get("treatment_type")),
        }
        if t.get("days_to_treatment_start") is not None:
            proc["performedDateTime"] = (
                dx_date + timedelta(days=int(t["days_to_treatment_start"]))
            ).isoformat()
        if not _missing(t.get("therapeutic_agents")):
            proc["note"] = [{"text": t["therapeutic_agents"]}]
        entries.append(proc)

    if slides:
        entries.append(
            {
                "resourceType": "ImagingStudy",
                "status": "available",
                "subject": ref,
                "series": [
                    {
                        "uid": s["file_id"],
                        "modality": {"code": "SM"},
                        "description": f"Diagnostic slide {s.get('file_name', '')}".strip(),
                    }
                    for s in slides
                ],
                "endpoint": [{"reference": GDC_DATA + slides[0]["file_id"]}],
            }
        )

    for gene, v in (proteins or {}).items():
        entries.append(
            _obs(
                ONKORAG + "onkorag-protein-abundance",
                _cc(HGNC, gene),
                subject=ref,
                valueQuantity={"value": round(v, 4), "unit": "log2 ratio"},
            )
        )

    bundle = {
        "resourceType": "Bundle",
        "type": "collection",
        "id": pid,
        "entry": [{"fullUrl": f"urn:onkorag:{pid}:{i}", "resource": r} for i, r in enumerate(entries)],
    }
    return bundle, dx_date
