"""SYNTHETIC data in MII-FHIR shape for offline development. No real patients. Not medical knowledge."""

from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np

from onkorag.core.domain import canon_label
from onkorag.encoders.genomics import ActionabilityRule
from onkorag.fhir.profiles import LOINC, MTB, ONKO
from onkorag.rag.corpus import Chunk
from onkorag.rag.llm import MockLLM

ICD = "http://fhir.de/CodeSystem/bfarm/icd-10-gm"
LNC = "http://loinc.org"
BM = "urn:onkorag:synthetic-biomarker"
OBDS = "urn:onkorag:obds-therapieart"
CONSENT_SYS = "urn:oid:2.16.840.1.113883.3.1937.777.24.5.3"
CONSENT_CODE = "2.16.840.1.113883.3.1937.777.24.5.3.8"


def _cc(system, code):
    return {"coding": [{"system": system, "code": code}]}


def _obs(profile, code_cc, **kw):
    return {
        "resourceType": "Observation",
        "meta": {"profile": [profile]},
        "status": "final",
        "code": code_cc,
        **kw,
    }


def _variant(gene, hgvs_p):
    comps = [
        {"code": _cc(LNC, LOINC["gene"]), "valueCodeableConcept": _cc("http://www.genenames.org", gene)},
        {"code": _cc(LNC, LOINC["hgvs_p"]), "valueCodeableConcept": _cc("http://varnomen.hgvs.org", hgvs_p)},
    ]
    return _obs(MTB + "mii-pr-mtb-variante", _cc(LNC, LOINC["variant"]), component=comps)


def _label(entity, stage, bm, variants, rng) -> set[str]:
    genes = {g for g, _ in variants}
    if entity == "C18":
        if stage <= 2:
            return {"OP"}
        if stage == 3:
            return {"OP", "CH"}
        return {"IM"} if bm.get("MSI") == "MSI-H" else {"CH"}
    if entity == "C34":
        if stage == 1:
            return {"OP"}
        if stage in (2, 3):
            return {"OP", "CH"} if rng.random() < 0.6 else {"CH", "ST"}
        if "EGFR" in genes:
            return {"ZS"}
        return {"IM"} if bm.get("PD-L1") == "high" else {"CH", "IM"}
    if entity == "C50":
        if bm.get("HER2") == "positive":
            return {"OP", "CH", "ZS"}
        if bm.get("HR") == "positive":
            return {"OP", "HO"} | ({"ST"} if stage >= 2 else set())
        return {"OP", "CH"}
    return {"OP", "ST", "CH"}  # C71


def make_record(i: int, rng: np.random.Generator, noise: float = 0.08):
    entity = str(rng.choice(["C18", "C34", "C50", "C71"], p=[0.3, 0.3, 0.3, 0.1]))
    stage = int(rng.choice([1, 2, 3, 4], p=[0.2, 0.3, 0.3, 0.2])) if entity != "C71" else 4
    bm, variants = {}, []
    if entity == "C18":
        bm["MSI"] = "MSI-H" if rng.random() < 0.15 else "MSS"
        if rng.random() < 0.1:
            variants.append(("BRAF", "p.V600E"))
        if rng.random() < 0.4:
            variants.append(("KRAS", "p.G12D"))
    elif entity == "C34":
        bm["PD-L1"] = "high" if rng.random() < 0.3 else "low"
        if rng.random() < 0.15:
            variants.append(("EGFR", "p.L858R"))
        if rng.random() < 0.1:
            variants.append(("KRAS", "p.G12C"))
    elif entity == "C50":
        bm["HR"] = "positive" if rng.random() < 0.7 else "negative"
        bm["HER2"] = "positive" if rng.random() < 0.15 else "negative"
        if rng.random() < 0.3:
            variants.append(("PIK3CA", "p.H1047R"))
    label = _label(entity, stage, bm, variants, rng)
    if rng.random() < noise:  # boards disagree with 'rules' sometimes
        opts = [["OP"], ["CH"], ["OP", "CH"], ["ST"], ["IM"]]
        label = set(opts[int(rng.integers(len(opts)))])
    roman = {1: "I", 2: "II", 3: "III", 4: "IV"}[stage]
    birth = date(1940, 1, 1) + timedelta(days=int(rng.integers(0, 365 * 50)))
    dx = date(2024, 1, 1) + timedelta(days=int(rng.integers(0, 700)))
    tnm_comps = [
        {"code": _cc(LNC, LOINC["cT"]), "valueCodeableConcept": _cc("urn:tnm", f"T{min(stage, 4)}")},
        {"code": _cc(LNC, LOINC["cN"]), "valueCodeableConcept": _cc("urn:tnm", f"N{1 if stage >= 3 else 0}")},
        {"code": _cc(LNC, LOINC["cM"]), "valueCodeableConcept": _cc("urn:tnm", f"M{1 if stage == 4 else 0}")},
    ]
    entries = [
        {
            "resourceType": "Patient",
            "id": f"p{i}",
            "birthDate": birth.isoformat(),
            "name": [{"family": "SYNTHETIC"}],
        },  # name is present on purpose: parser must drop it
        {
            "resourceType": "Condition",
            "meta": {"profile": [ONKO + "mii-pr-onko-diagnose-primaertumor"]},
            "code": _cc(ICD, f"{entity}.9"),
            "onsetDateTime": dx.isoformat(),
        },
        _obs(
            ONKO + "mii-pr-onko-tnm-klassifikation",
            _cc(LNC, "21908-9"),
            valueCodeableConcept=_cc("urn:uicc", roman),
            component=tnm_comps,
        ),
        _obs(
            ONKO + "mii-pr-onko-grading",
            _cc(LNC, "33732-9"),
            valueCodeableConcept=_cc("urn:grading", f"G{int(rng.integers(1, 4))}"),
        ),
        *[
            _obs(MTB + "mii-pr-mtb-molekularer-biomarker", _cc(BM, k), valueCodeableConcept=_cc(BM, v))
            for k, v in bm.items()
        ],
        *[_variant(g, p) for g, p in variants],
        {
            "resourceType": "CarePlan",
            "meta": {"profile": [ONKO + "mii-pr-onko-tumorkonferenz"]},
            "status": "completed",
            "intent": "plan",
            "activity": [
                {"detail": {"status": "completed", "code": _cc(OBDS, code)}} for code in sorted(label)
            ],
        },
    ]
    bundle = {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": r} for r in entries]}
    consent_ok = rng.random() > 0.05
    consents = [
        {
            "resourceType": "Consent",
            "status": "active",
            "provision": {
                "type": "deny",
                "provision": [
                    {
                        "type": "permit" if consent_ok else "deny",
                        "period": {"start": "2023-01-01", "end": "2053-01-01"},
                        "code": [_cc(CONSENT_SYS, CONSENT_CODE)],
                    }
                ],
            },
        }
    ]
    return f"p{i}", bundle, consents, canon_label(label)


def records(n: int, seed: int = 0):
    rng = np.random.default_rng(seed)
    return [make_record(i, rng)[:3] for i in range(n)]


def corpus() -> list[Chunk]:
    S = "[SYNTHETIC, not clinical guidance] "
    rows = [
        (
            "c18-op",
            "C18",
            ("OP",),
            "In localized colon carcinoma UICC stage I to III oncological resection with lymphadenectomy is the primary therapy.",
        ),
        (
            "c18-ch",
            "C18",
            ("CH",),
            "For colon carcinoma UICC stage III adjuvant chemotherapy after R0 resection is recommended.",
        ),
        (
            "c18-ch4",
            "C18",
            ("CH",),
            "In metastatic colorectal carcinoma UICC stage IV systemic chemotherapy is the backbone of first-line therapy.",
        ),
        (
            "c18-im",
            "C18",
            ("IM",),
            "In metastatic colorectal carcinoma with MSI-H dMMR first-line checkpoint inhibitor immunotherapy is an option.",
        ),
        (
            "c34-op",
            "C34",
            ("OP",),
            "In NSCLC stage I anatomical lung resection is the standard of care for operable patients.",
        ),
        (
            "c34-ch",
            "C34",
            ("CH",),
            "In NSCLC stage II to III platinum-based chemotherapy is combined with local therapy.",
        ),
        (
            "c34-st",
            "C34",
            ("ST",),
            "In unresectable NSCLC stage III definitive radiotherapy with concurrent chemotherapy is used.",
        ),
        (
            "c34-zs",
            "C34",
            ("ZS",),
            "In metastatic NSCLC with activating EGFR mutation an EGFR tyrosine kinase inhibitor is first-line targeted therapy.",
        ),
        (
            "c34-im",
            "C34",
            ("IM",),
            "In metastatic NSCLC without driver alteration and high PD-L1 expression checkpoint inhibitor immunotherapy is an option.",
        ),
        (
            "c50-op",
            "C50",
            ("OP",),
            "In early breast carcinoma surgery is breast-conserving or mastectomy with axillary staging.",
        ),
        (
            "c50-ho",
            "C50",
            ("HO",),
            "In hormone receptor positive breast carcinoma adjuvant endocrine hormone therapy is indicated.",
        ),
        (
            "c50-st",
            "C50",
            ("ST",),
            "After breast-conserving surgery adjuvant radiotherapy of the breast is standard in breast carcinoma stage II.",
        ),
        (
            "c50-zs",
            "C50",
            ("ZS",),
            "In HER2 positive breast carcinoma HER2-targeted therapy is combined with chemotherapy.",
        ),
        (
            "c50-ch",
            "C50",
            ("CH",),
            "In triple negative or HER2 positive breast carcinoma chemotherapy is part of standard therapy.",
        ),
        (
            "c71-all",
            "C71",
            ("OP", "ST", "CH"),
            "In glioblastoma maximal safe resection is followed by radiotherapy with concomitant and adjuvant temozolomide chemotherapy.",
        ),
    ]
    return [
        Chunk(id=i, source=f"SYNTHETIC-LL {e}", text=S + t, entity=e, therapy_codes=c) for i, e, c, t in rows
    ]


def rules() -> list[ActionabilityRule]:
    return [
        ActionabilityRule("EGFR", "L858R", "C34", "ZS", "EGFR-TKI", "1"),
        ActionabilityRule("KRAS", "G12C", "C34", "ZS", "KRAS-G12C inhibitor", "1"),
        ActionabilityRule("BRAF", "V600E", "C18", "ZS", "BRAF+EGFR inhibition", "1"),
        ActionabilityRule("PIK3CA", "H1047R", "C50", "ZS", "PI3K-alpha inhibitor", "1"),
    ]


HALLUCINATIONS = [
    "Chemotherapy is recommended for stage I colon carcinoma without resection.",
    "Radiotherapy is the standard first-line therapy for metastatic EGFR mutated NSCLC.",
    "Checkpoint inhibitor immunotherapy is contraindicated in MSI-H colorectal carcinoma.",
    "Endocrine therapy replaces surgery in early hormone receptor positive breast carcinoma.",
    "Temozolomide alone without radiotherapy is the standard in glioblastoma.",
]


class NoisyMockLLM(MockLLM):
    """Injects 0-2 unsupported claims per option at random, and remembers which were injected."""

    def __init__(self, seed: int = 0, rate: float = 0.5):
        super().__init__()
        self.rng, self.rate = np.random.default_rng(seed), rate

    def complete_json(self, system, user):
        self.hallucinate = [
            h for h in HALLUCINATIONS if self.rng.random() < self.rate / len(HALLUCINATIONS) * 2
        ]
        return super().complete_json(system, user)


def dump(path_prefix: str, n: int = 20, seed: int = 0) -> None:
    for pid, bundle, consents in records(n, seed):
        with open(f"{path_prefix}{pid}.json", "w") as f:
            json.dump({"bundle": bundle, "consents": consents}, f, indent=1)
