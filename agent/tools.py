"""APIs the agent may call. The LLM selects among the tools that are *available*; a tool is only
offered if its backend is configured and its host passes the egress policy.

Every tool returns Evidence items with stable ids; claims may only cite ids that a tool returned
inside the same subtree of the prompt tree.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Callable

import requests

from onkorag.core.domain import PatientCase
from onkorag.encoders.genomics import LEVELS, ActionabilityRule
from onkorag.privacy.egress import EgressBlocked, EgressPolicy
from onkorag.rag.retriever import BM25Retriever


@dataclass(frozen=True)
class Evidence:
    id: str
    source: str
    text: str
    therapy_codes: tuple[str, ...] = ()
    source_type: str = "public_reference"
    source_date: str | None = None
    evidence_level: str | None = None
    population_match: str = "unknown"
    entity: str = "*"
    histology: tuple[str, ...] = ()
    stages: tuple[str, ...] = ()
    biomarkers: tuple[str, ...] = ()
    retrieval_score: float | None = None
    evidence_quality: str | None = None
    treatment_line: str | None = None
    required_criteria: tuple[dict, ...] = ()
    exclusionary_criteria: tuple[dict, ...] = ()
    regimen: dict | None = None


@dataclass
class ToolResult:
    ok: bool
    evidence: list[Evidence] = field(default_factory=list)
    message: str = ""


class Tool:
    name: str = ""
    description: str = ""
    params: dict[str, str] = {}  # name -> "str" | "int"; all optional unless listed in required
    required: tuple[str, ...] = ()

    def available(self) -> bool:
        return True

    def spec(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "params": self.params,
            "required": list(self.required),
        }

    def validate(self, args: dict) -> str | None:
        if not isinstance(args, dict):
            return "args must be an object"
        missing = [r for r in self.required if r not in args]
        if missing:
            return f"missing args: {missing}"
        unknown = [k for k in args if k not in self.params]
        return f"unknown args: {unknown}" if unknown else None

    def run(self, args: dict) -> ToolResult:  # pragma: no cover - interface
        raise NotImplementedError


class GuidelineSearch(Tool):
    name = "guideline_search"
    description = "Metadata-filtered lexical/semantic search (when embeddings are configured), reranked for evidence level, match, and recency. Supports tumor, histology, stage, biomarker, source type, and date filters."
    params = {
        "query": "str",
        "entity": "str",
        "therapy_code": "str",
        "histology": "str",
        "stage": "str",
        "biomarker": "str",
        "not_after": "str",
        "source_types": "str",
        "k": "int",
    }
    required = ("query",)

    FAMILY_ENTITIES = {
        "breast": {"C50"},
        "lung": {"C34"},
        "brain": {"C71"},
        "colon": {"C18", "C19"},
        "rectal": {"C20"},
        "prostate": {"C61"},
        "melanoma": {"C43"},
        "peritoneal": {"C48", "C56"},
    }

    def __init__(self, retriever: BM25Retriever, public_records: list[dict] | None = None):
        self.r = retriever
        self.public_records = list(public_records or [])

    @classmethod
    def from_jsonl(cls, retriever: BM25Retriever, path: str | None):
        if not path:
            return cls(retriever)
        rows = []
        with open(path, encoding="utf-8") as stream:
            for line_no, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if not isinstance(row, dict) or not row.get("id") or not row.get("family"):
                    raise ValueError(f"Invalid public evidence record on line {line_no}")
                rows.append(row)
        return cls(retriever, rows)

    def run(self, args):
        context = {
            k: args[k] for k in ("entity", "histology", "stage", "biomarker", "not_after") if args.get(k)
        }
        if args.get("source_types"):
            context["source_types"] = [x.strip() for x in args["source_types"].split(",") if x.strip()]
        requested = max(1, int(args.get("k", 3)))
        hits = self.r.search(
            args["query"],
            k=max(requested * 4, requested),
            entity=args.get("entity"),
            therapy_code=args.get("therapy_code"),
            context=context,
        )

        def evidence_quality(chunk, relevance):
            # Retrieval relevance is the primary signal; evidence type and patient match
            # break ties, while older evidence receives a small penalty.
            quality = {"guideline": 0.18, "clinical_study": 0.10}.get(chunk.source_type, -0.12)
            match = {"exact": 0.12, "matched_entity_stage": 0.10, "matched_entity": 0.06, "unknown": 0.0}.get(
                chunk.population_match, 0.0
            )
            pub_year = (chunk.publication_date or "")[:4]
            age_penalty = 0.0
            if pub_year.isdigit():
                age_penalty = min(0.12, max(0, date.today().year - int(pub_year)) * 0.008)
            return float(relevance) + quality + match - age_penalty

        ranked = sorted(hits, key=lambda pair: evidence_quality(pair[0], pair[1]), reverse=True)[:requested]
        ev = [
            Evidence(
                c.id,
                c.source,
                c.text,
                c.therapy_codes,
                c.source_type,
                c.publication_date,
                c.evidence_level,
                c.population_match,
                c.entity,
                c.histology,
                c.stages,
                c.biomarkers,
                evidence_quality(c, score),
                c.evidence_quality,
                c.treatment_line,
                c.required_criteria,
                c.exclusionary_criteria,
                c.regimen,
            )
            for c, score in ranked
        ]
        if self.public_records:
            requested_types = set(context.get("source_types", []))
            raw_entity = str(args.get("entity", "")).upper()
            entity = raw_entity.split(".", 1)[0]
            tokens = set(re.findall(r"[a-z0-9][a-z0-9+.-]{2,}", args["query"].casefold()))
            supplemental = []
            for row in self.public_records:
                family = str(row.get("family", "")).casefold()
                if entity and entity not in self.FAMILY_ENTITIES.get(family, {entity}):
                    continue
                source_type = row.get("source_type")
                mapped_type = "clinical_study" if source_type == "clinical_trial" else source_type
                if (
                    requested_types
                    and mapped_type not in requested_types
                    and source_type not in requested_types
                ):
                    continue
                if args.get("not_after") and row.get("source_date"):
                    try:
                        published = date.fromisoformat(str(row["source_date"]))
                    except ValueError:
                        try:
                            published = datetime.strptime(row["source_date"], "%b %d, %Y").date()
                        except (ValueError, AttributeError):
                            published = None
                    if published and published > date.fromisoformat(args["not_after"]):
                        continue
                text = str(row.get("text", ""))
                extra_text = text
                extras = []
                if source_type == "drug_label":
                    try:
                        parsed = json.loads(text)
                    except json.JSONDecodeError:
                        parsed = {}
                    if any(word in args["query"].casefold() for word in ("dose", "dosage", "schedule")):
                        extra_text = str(parsed.get("dosage_excerpt") or "")
                        suffix = "dosage"
                    elif "indication" in args["query"].casefold():
                        extra_text = str(parsed.get("indication_excerpt") or "")
                        suffix = "indication"
                    else:
                        extra_text = (
                            str(parsed.get("indication_excerpt") or "")
                            + " "
                            + str(parsed.get("dosage_excerpt") or "")
                        )
                        suffix = "label"
                    if not parsed.get("indication_matches_family"):
                        continue
                    if suffix == "dosage":
                        # Public label dosage is retrievable as patient evidence only when
                        # the case at least supplies stage and any label-specific biomarker.
                        if not args.get("stage"):
                            continue
                        requirements = {
                            "osimertinib": ("egfr",),
                            "alectinib": ("alk",),
                            "trastuzumab": ("her2",),
                            "olaparib": ("brca1", "brca2"),
                            "dabrafenib": ("braf",),
                            "trametinib": ("braf",),
                            "pembrolizumab": ("msi", "pd-l1", "pdl1", "tmb"),
                            "nivolumab": ("msi", "pd-l1", "pdl1"),
                        }
                        required = requirements.get(str(parsed.get("ingredient_query", "")).casefold(), ())
                        patient_biomarkers = str(args.get("biomarker", "")).casefold()

                        def marker_state(aliases):
                            for part in re.split(r"[,;]", patient_biomarkers):
                                if not any(alias in part for alias in aliases):
                                    continue
                                if re.search(r"negative|not detected|wild ?type|absent", part):
                                    return "negative"
                                if re.search(
                                    r"positive|detected|mutation|exon\s|p\.|c\.|high|amplified", part
                                ):
                                    return "positive"
                            return "unknown"

                        if required and not any(marker_state((marker,)) == "positive" for marker in required):
                            continue
                        if required and any(marker_state((marker,)) == "negative" for marker in required):
                            continue
                        if str(parsed.get("ingredient_query", "")).casefold() == "palbociclib":
                            hr_positive = (
                                marker_state(("er_status", "estrogen receptor")) == "positive"
                                or marker_state(("pr_status", "progesterone receptor")) == "positive"
                            )
                            her2_negative = marker_state(("her2",)) == "negative"
                            if not (
                                hr_positive
                                and her2_negative
                                and re.search(r"(?:iv|4|m1)", str(args.get("stage", "")), re.I)
                            ):
                                continue
                        if re.search(
                            r"metastatic", str(parsed.get("indication_excerpt", "")), re.I
                        ) and not re.search(r"(?:iv|4|m1|metastatic)", str(args.get("stage", "")), re.I):
                            continue
                    if extra_text.strip():
                        extras.append((suffix, extra_text))
                else:
                    extras.append(("", extra_text))
                for suffix, passage in extras:
                    words = set(re.findall(r"[a-z0-9][a-z0-9+.-]{2,}", passage.casefold()))
                    overlap = len(tokens & words)
                    if tokens and overlap == 0 and source_type not in {"evidence_summary"}:
                        continue
                    score = overlap / max(1, len(tokens))
                    if source_type == "evidence_summary":
                        score += 0.18
                    elif source_type == "clinical_trial":
                        score += 0.10
                    elif source_type == "drug_label":
                        score += 0.05
                    eid = row["id"] + (":" + suffix if suffix else "")
                    supplemental.append(
                        (
                            score,
                            Evidence(
                                eid,
                                row.get("source", "public source"),
                                passage,
                                source_type=mapped_type,
                                source_date=row.get("source_date"),
                                population_match="matched_entity" if entity else "unknown",
                                entity=entity or "*",
                                retrieval_score=score,
                                evidence_quality=row.get("clinical_use"),
                            ),
                        )
                    )
            combined = [(float(item.retrieval_score or 0.0), item) for item in ev]
            combined.extend((score + 0.15, item) for score, item in supplemental)
            best_by_id = {}
            for score, item in combined:
                if item.id not in best_by_id or score > best_by_id[item.id][0]:
                    best_by_id[item.id] = (score, item)
            ev = [
                item for _, item in sorted(best_by_id.values(), key=lambda x: x[0], reverse=True)[:requested]
            ]
        return ToolResult(True, ev, f"{len(ev)} chunks")


class ActionabilityLookup(Tool):
    name = "actionability_lookup"
    description = "Curated gene/alteration actionability table (CIViC/OncoKB-style levels) for an entity."
    params = {"gene": "str", "alteration": "str", "entity": "str"}
    required = ("gene",)

    def __init__(self, rules: list[ActionabilityRule]):
        self.rules = rules

    def run(self, args):
        gene, alt, ent = args["gene"], (args.get("alteration") or "").replace("p.", ""), args.get("entity")
        hits = [
            r
            for r in self.rules
            if r.gene == gene
            and (not ent or r.entity in ("*", ent))
            and (not alt or re.search(r.alteration, alt))
        ]
        hits.sort(key=lambda r: -LEVELS.get(r.level, 0))
        ev = [
            Evidence(
                f"rule:{r.gene}:{r.alteration}:{r.entity}",
                "local actionability table",
                f"{r.gene} {r.alteration} in {r.entity} is actionable with {r.drug_class} "
                f"targeted therapy at evidence level {r.level}.",
                (r.therapy_code,),
                "public_reference",
                None,
                r.level,
                "unknown",
                r.entity,
            )
            for r in hits
        ]
        return ToolResult(True, ev, "no curated evidence" if not ev else f"{len(ev)} rules")


class CohortStats(Tool):
    name = "cohort_stats"
    description = (
        "Distribution of first-line therapy combinations among reference-cohort cases with the same "
        "entity and stage group. Describes past practice, not best practice."
    )
    params = {"entity": "str", "stage": "str"}
    required = ("entity",)

    def __init__(self, cases: list[PatientCase], cohort_name: str, min_n: int = 10):
        self.cases, self.cohort, self.min_n = [c for c in cases if c.board_label], cohort_name, min_n

    @staticmethod
    def _group(stage: str | None) -> str:
        m = re.match(r"(IV|III|II|I|0)", (stage or "").upper())
        return m.group(1) if m else "?"

    def run(self, args):
        ent, grp = args["entity"], self._group(args.get("stage"))
        sel = [c for c in self.cases if c.entity == ent and (grp == "?" or self._group(c.uicc_stage) == grp)]
        if len(sel) < self.min_n:  # small cells are not reported (re-identification / noise)
            return ToolResult(True, [], f"fewer than {self.min_n} cases")
        cnt = Counter(c.board_label for c in sel).most_common(4)
        parts = ", ".join(f"{lab} {100 * k / len(sel):.0f}%" for lab, k in cnt)
        codes = tuple(sorted({x for lab, _ in cnt for x in lab.split("+")}))
        return ToolResult(
            True,
            [
                Evidence(
                    f"cohort:{self.cohort}:{ent}:{grp}",
                    f"{self.cohort} cohort statistics",
                    f"In the {self.cohort} cohort, {ent} stage {grp} cases (n={len(sel)}) received {parts}.",
                    codes,
                    "observed_treatment",
                    None,
                    "descriptive_cohort_frequency",
                    "matched_entity_stage",
                    ent,
                    (),
                    (grp,) if grp != "?" else (),
                    (),
                )
            ],
        )


class TrialSearch(Tool):
    """ClinicalTrials.gov API v2. External host: only offered if allow-listed.
    The query contains disease + gene terms derived from the case (no identifiers)."""

    name = "trial_search"
    description = (
        "Search recruiting trials on ClinicalTrials.gov by condition and term (e.g. gene + alteration)."
    )
    params = {"condition": "str", "term": "str", "k": "int"}
    required = ("condition",)
    URL = "https://clinicaltrials.gov/api/v2/studies"

    def __init__(self, egress: EgressPolicy, session: requests.Session | None = None):
        self.egress, self.s = egress, session or requests.Session()

    def available(self) -> bool:
        try:
            self.egress.check(self.URL)
            return True
        except EgressBlocked:
            return False

    def run(self, args):
        self.egress.check(self.URL)
        r = self.s.get(
            self.URL,
            timeout=30,
            params={
                "query.cond": args["condition"],
                "query.term": args.get("term", ""),
                "filter.overallStatus": "RECRUITING",
                "pageSize": int(args.get("k", 3)),
                "format": "json",
            },
        )
        r.raise_for_status()
        ev = []
        for st in r.json().get("studies", []):
            p = st.get("protocolSection", {})
            nct = p.get("identificationModule", {}).get("nctId", "NCT?")
            title = p.get("identificationModule", {}).get("briefTitle", "")
            ev.append(
                Evidence(
                    f"trial:{nct}",
                    "ClinicalTrials.gov",
                    f"Recruiting trial {nct}: {title}.",
                    (),
                    "clinical_study",
                    p.get("statusModule", {}).get("studyFirstSubmitDate"),
                    "trial_registry",
                    "eligibility_not_assessed",
                )
            )
        return ToolResult(True, ev, f"{len(ev)} trials")


class VariantEffect(Tool):
    name = "variant_effect"
    description = "Protein-LM masked-marginal score for a missense variant (negative = likely damaging)."
    params = {"gene": "str", "hgvs_p": "str"}
    required = ("gene", "hgvs_p")

    def __init__(self, scorer: Callable | None):
        self.scorer = scorer  # e.g. encoders.proteomics.ESMScorer(...).score

    def available(self) -> bool:
        return self.scorer is not None

    def run(self, args):
        from onkorag.core.domain import Variant

        s = self.scorer(Variant(gene=args["gene"], hgvs_p=args["hgvs_p"]))
        if s is None:
            return ToolResult(True, [], "not scorable (non-missense or transcript mismatch)")
        return ToolResult(
            True,
            [
                Evidence(
                    f"esm:{args['gene']}:{args['hgvs_p']}",
                    "protein language model",
                    f"{args['gene']} {args['hgvs_p']} has masked-marginal score {s:.2f}.",
                )
            ],
        )


class ToolRegistry:
    def __init__(self, tools: list[Tool]):
        self.tools = {t.name: t for t in tools if t.available()}
        self.offline = sorted(t.name for t in tools if not t.available())

    def specs(self) -> list[dict]:
        return [t.spec() for t in self.tools.values()]

    def call(self, name: str, args: dict) -> ToolResult:
        t = self.tools.get(name)
        if t is None:
            return ToolResult(False, [], f"tool '{name}' not available; choose from {sorted(self.tools)}")
        err = t.validate(args)
        if err:
            return ToolResult(False, [], err)
        try:
            return t.run(args)
        except Exception as e:  # tool failure must not crash the agent; it is logged in the trace
            return ToolResult(False, [], f"{type(e).__name__}: {e}")
