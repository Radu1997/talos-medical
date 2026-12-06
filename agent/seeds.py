"""Seed prompts per MII FHIR profile role.

For every resource whose profile maps to a role (fhir/profiles.py), the agent instantiates that
role's seed prompts. Seeds are the roots of the recursive prompt tree. The Tumorkonferenz CarePlan
is deliberately absent: it is the label and is stripped from the input before the agent sees it.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from onkorag.core.domain import PatientCase
from onkorag.fhir.profiles import PROFILE_ROLES, role_of


@dataclass(frozen=True)
class SeedPrompt:
    template: str
    tool_hints: tuple[str, ...] = ()   # suggested, not mandatory: the LLM selects tools itself
    priority: int = 1                  # 0 = always run first


SEEDS: dict[str, list[SeedPrompt]] = {
    "primary_tumor": [
        SeedPrompt("Which guideline applies to {icd10}{morph_paren} and what is the standard first-line "
                   "treatment sequence?", ("guideline_search",), 0)],
    "tnm": [
        SeedPrompt("What are guideline first-line options for {entity} at UICC stage {stage} ({t} {n} {m})?",
                   ("guideline_search", "cohort_stats"), 0),
        SeedPrompt("Is the intent curative or palliative for {entity} with {m}, and what does that imply?",
                   ("guideline_search",))],
    "grading": [
        SeedPrompt("Does grading {grading} change treatment intensity for {entity} stage {stage}?",
                   ("guideline_search",))],
    "histology": [
        SeedPrompt("Which histology-specific considerations apply to ICD-O-3 {morphology} in {entity}?",
                   ("guideline_search",))],
    "variant": [
        SeedPrompt("Is {gene} {hgvs_p} actionable in {entity}? Give evidence level and drug class.",
                   ("actionability_lookup", "guideline_search"), 0),
        SeedPrompt("Are there recruiting clinical trials for {gene} {hgvs_p} in {entity}?", ("trial_search",)),
        SeedPrompt("What is the predicted functional effect of {gene} {hgvs_p}?", ("variant_effect",), 2)],
    "biomarker": [
        SeedPrompt("What does {name} = {value} imply for systemic therapy in {entity}?",
                   ("guideline_search",), 0)],
    "therapy_op": [SeedPrompt("After prior surgery, which adjuvant or further options exist for {entity} "
                              "stage {stage}?", ("guideline_search",))],
    "therapy_st": [SeedPrompt("After prior radiotherapy, which options remain for {entity}?", ("guideline_search",))],
    "therapy_sys": [SeedPrompt("After prior systemic therapy {code}, which next-line options exist for {entity}?",
                               ("guideline_search",))],
    "patho_finding": [SeedPrompt("How does the pathology finding {name} = {value} affect therapy in {entity}?",
                                 ("guideline_search",))],
    "protein": [SeedPrompt("Is protein abundance {name} = {value} (log2 ratio) therapy-relevant in {entity}?",
                           ("guideline_search",), 2)],
    "imaging": [SeedPrompt("Is {modality} imaging ({description}) relevant for local therapy planning in "
                           "{entity}?", ("guideline_search",), 2)],
}


@dataclass
class Task:
    prompt: str
    role: str
    profile: str | None
    hints: dict = field(default_factory=dict)
    tool_hints: tuple[str, ...] = ()
    priority: int = 1

    @property
    def key(self) -> str:
        return hashlib.sha1(" ".join(self.prompt.lower().split()).encode()).hexdigest()[:12]


class _Safe(dict):
    def __missing__(self, k):
        return "unknown"


def _base(c: PatientCase) -> dict:
    return {"entity": c.entity, "icd10": c.icd10 or "unknown", "morphology": c.icdo3_morphology or "unknown",
            "stage": c.uicc_stage or "unknown", "t": c.t or "Tx", "n": c.n or "Nx", "m": c.m or "Mx",
            "grading": c.grading or "unknown",
            "morph_paren": f" (ICD-O-3 {c.icdo3_morphology})" if c.icdo3_morphology else ""}


def _render(role: str, profile: str | None, slots: dict) -> list[Task]:
    out = []
    for s in SEEDS.get(role, []):
        out.append(Task(s.template.format_map(_Safe(slots)), role, profile,
                        {k: v for k, v in slots.items() if v not in (None, "unknown", "") and k != "morph_paren"}, s.tool_hints, s.priority))
    return out


def seeds_for(bundle: dict, case: PatientCase, max_priority: int = 1) -> tuple[list[Task], list[str]]:
    """Returns (seed tasks, profiles present in the bundle that have no seed set)."""
    base = _base(case)
    roles: dict[str, str | None] = {}
    unhandled: set[str] = set()
    for e in bundle.get("entry", []):
        res = e.get("resource", {})
        r = role_of(res)
        if r is not None:
            roles.setdefault(r, next(iter(res.get("meta", {}).get("profile", [])), None))
        else:
            unhandled |= {p for p in res.get("meta", {}).get("profile", [])
                          if p.split("|")[0].rsplit("/", 1)[-1] not in PROFILE_ROLES}
        if res.get("resourceType") == "ImagingStudy":
            roles.setdefault("imaging", None)
    tasks: list[Task] = []
    for role, profile in roles.items():
        if role == "variant":
            for v in case.variants:
                tasks += _render(role, profile, {**base, "gene": v.gene, "hgvs_p": v.hgvs_p or v.hgvs_c or ""})
        elif role == "biomarker":
            for k, v in case.biomarkers.items():
                tasks += _render(role, profile, {**base, "name": k, "value": v})
        elif role == "patho_finding":
            for k, v in case.patho_findings.items():
                tasks += _render(role, profile, {**base, "name": k, "value": v})
        elif role == "protein":
            for k, v in case.proteins.items():
                tasks += _render(role, profile, {**base, "name": k, "value": round(v, 2)})
        elif role == "therapy_sys":
            for code in sorted(set(case.prior_therapies) - {"OP", "ST"}):
                tasks += _render(role, profile, {**base, "code": code})
        elif role in ("therapy_op", "therapy_st"):
            code = "OP" if role == "therapy_op" else "ST"
            if code in case.prior_therapies:
                tasks += _render(role, profile, base)
        elif role == "imaging":
            for im in case.imaging:
                tasks += _render(role, profile, {**base, "modality": im.modality,
                                                 "description": im.description or ""})
        elif role in SEEDS:
            tasks += _render(role, profile, base)
    seen, uniq = set(), []
    for t in sorted(tasks, key=lambda t: t.priority):
        if t.priority <= max_priority and t.key not in seen:
            seen.add(t.key)
            uniq.append(t)
    return uniq, sorted(unhandled)
