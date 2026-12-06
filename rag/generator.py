"""Builds the prompt from the MINIMISED case + conformal candidate set + retrieved evidence,
parses structured output, and scores each claim's support by its cited chunk."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date

import numpy as np

from onkorag.core.domain import PatientCase
from onkorag.rag.corpus import Chunk
from onkorag.rag.llm import LLM
from onkorag.rag.retriever import BM25Retriever
from onkorag.rag.entailment import NLIScorer

SYSTEM = (
    "You draft evidence summaries for a tumour board. You do NOT decide treatment. "
    "For each candidate therapy, write short factual claims. Every claim must cite the id of an "
    "evidence chunk that directly supports it. Use only the provided evidence. "
    'Return JSON: {"options":[{"therapy":str,"claims":[{"text":str,"citations":[str]}]}]}'
)

THERAPY_DE = {"OP": "Operation Resektion", "ST": "Strahlentherapie Radiotherapie",
              "CH": "Chemotherapie", "IM": "Immuntherapie Checkpoint", "ZS": "zielgerichtete Therapie",
              "HO": "Hormontherapie endokrin"}


def case_summary(c: PatientCase) -> dict:
    """Only clinical facts. No pseudonym, no dates, no free text."""
    return {"entity": c.entity, "icd10": c.icd10, "morphology": c.icdo3_morphology, "T": c.t, "N": c.n, "M": c.m,
            "uicc": c.uicc_stage, "grading": c.grading,
            "variants": [f"{v.gene} {v.hgvs_p or ''}".strip() for v in c.variants],
            "biomarkers": c.biomarkers, "pathology_findings": c.patho_findings,
            "protein_measurements": c.proteins, "prior_therapies": c.prior_therapies}


def query_for(c: PatientCase, label: str) -> str:
    parts = [c.icd10 or "", c.uicc_stage or "", *[THERAPY_DE.get(t, t) for t in label.split("+")]]
    parts += [f"{v.gene} {v.hgvs_p or ''}" for v in c.variants] + list(c.biomarkers.values())
    return " ".join(parts)


def support_score(claim: str, cited: list[Chunk]) -> float:
    """Compatibility entrypoint using the default pinned NLI model."""
    global _default_scorer
    if _default_scorer is None:
        _default_scorer = NLIScorer()
    return _default_scorer(claim, cited)


_default_scorer = None


@dataclass
class Claim:
    therapy: str
    text: str
    citations: list[str]
    score: float


class RationaleGenerator:
    def __init__(self, retriever: BM25Retriever, llm: LLM, k: int = 3, *, scorer=None):
        self.ret, self.llm, self.k = retriever, llm, k
        self.scorer = scorer or NLIScorer()
        self.by_id = {c.id: c for c in retriever.chunks}

    def run(self, case: PatientCase, labels: list[str]) -> list[Claim]:
        context = {"entity": case.entity, "histology": case.icdo3_morphology,
                   "stage": case.uicc_stage, "biomarker": list(case.biomarkers.values()),
                   "not_after": date.today().isoformat()}
        candidates = []
        for lab in labels:
            ev: dict[str, Chunk] = {}
            for code in lab.split("+"):
                for ch, _ in self.ret.search(query_for(case, lab), k=self.k, entity=case.entity,
                                             therapy_code=code, context=context):
                    ev[ch.id] = ch
            candidates.append({"therapy": lab, "evidence": [
                {"id": c.id, "source": c.source, "source_type": c.source_type,
                 "publication_date": c.publication_date, "entity": c.entity,
                 "histology": list(c.histology), "stages": list(c.stages),
                 "biomarkers": list(c.biomarkers), "evidence_level": c.evidence_level,
                 "population_match": c.population_match, "text": c.text} for c in ev.values()]})
        user = "### DATA\n" + json.dumps({"case": case_summary(case), "candidates": candidates},
                                         ensure_ascii=False)
        out = self.llm.complete_json(SYSTEM, user)
        claims = []
        allowed = {lab: {e["id"] for e in cand["evidence"]} for lab, cand in zip(labels, candidates)}
        for opt in out.get("options", []):
            lab = opt.get("therapy")
            if lab not in allowed:
                continue  # model invented a therapy outside the conformal set -> drop
            for cl in opt.get("claims", []):
                cites = [c for c in cl.get("citations", []) if c in allowed[lab]]  # no foreign citations
                chunks = [self.by_id[c] for c in cites]
                assessment = self.scorer.assess(cl.get("text", ""), chunks)
                if assessment["status"] == "scored":
                    claims.append(Claim(lab, cl.get("text", ""), cites, assessment["score"]))
        return claims

    @staticmethod
    def scores(claims: list[Claim]) -> np.ndarray:
        return np.array([c.score for c in claims])
