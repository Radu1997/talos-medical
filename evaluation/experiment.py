"""Corpus-derived bundles -> model -> MTB CarePlan -> narrative + separate uncertainty."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from onkorag.agent.core import AgentBudget, RecursiveAgent
from onkorag.agent.mock import MockAgentLLM
from onkorag.agent.plan import careplan_to_text
from onkorag.core.config import Config
from onkorag.data.synthetic import load_dataset
from onkorag.agent.tools import CohortStats, GuidelineSearch, ToolRegistry
from onkorag.encoders.huggingface import HuggingFaceTextEncoder
from onkorag.encoders.patient import PatientEncoder, build_patient_encoders
from onkorag.fhir.parser import parse_bundle
from onkorag.model.features import Featurizer
from onkorag.planning.pipeline import OncoPipeline
from onkorag.privacy.audit import AuditLog
from onkorag.privacy.egress import EgressPolicy
from onkorag.privacy.pseudonym import Pseudonymizer
from onkorag.rag.corpus import Chunk, load_jsonl
from onkorag.rag.entailment import NLIScorer, MockSupportScorer
from onkorag.rag.generator import RationaleGenerator
from onkorag.rag.llm import MockLLM, OpenAICompatibleLLM
from onkorag.rag.retriever import BM25Retriever


def _json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")


def build_experiment(cfg, dataset, audit_path, *, mock=False, evidence_path=None, llm=None,
                     claim_calibration=False, literature_chunks=None, extractive_only=True,
                     pseudonymizer=None):
    manifest, splits = load_dataset(dataset)
    if claim_calibration:
        midpoint = len(splits["calibration"]) // 2
        if midpoint < 1:
            raise ValueError("Need at least two calibration donors for separate treatment and claim calibration")
        splits["claim_calibration"] = splits["calibration"][midpoint:]
        splits["calibration"] = splits["calibration"][:midpoint]
    pseudo = pseudonymizer or Pseudonymizer(b"onkorag-public-synthetic-experiment-only-key")
    def cases(partition):
        result = []
        for row, bundle in partition:
            case = parse_bundle(bundle, pseudo(row["id"]))
            case.board_label = row["label"]  # sidecar labels, never serialized into LLM prompts
            result.append(case)
        return result
    train, calibration = cases(splits["train"]), cases(splits["calibration"])
    if len({c.board_label for c in train}) < 2:
        raise ValueError("Training partition needs at least two treatment labels; generate more cases")
    egress = EgressPolicy(cfg.privacy.egress_allowlist)
    if not mock and llm is None:
        if not cfg.llm.token():
            raise ValueError(f"Set [llm].api_key or {cfg.llm.api_key_env} before a live run")
        llm = OpenAICompatibleLLM(cfg.llm.base_url, cfg.llm.model, egress,
                                 cfg.llm.temperature, cfg.llm.timeout, cfg.llm.token(),
                                 min_interval_seconds=cfg.llm.min_interval_seconds, max_tokens=cfg.llm.max_tokens,
                                 chat_template_kwargs=cfg.llm.chat_template_kwargs)
    llm = llm or MockAgentLLM()
    encoders = []
    if not mock:
        encoders.extend(build_patient_encoders(cfg, egress, case_key=pseudo))
    if cfg.huggingface.enabled and not mock:
        encoders.append(HuggingFaceTextEncoder(cfg.huggingface, egress))
    cohort = CohortStats(train, "GDC-derived training templates (received treatments, not recommendations)")
    # Searchable training-only cohort facts; NEVER use synthetic guideline assertions.
    chunks = []
    for entity in sorted({c.entity for c in train}):
        for evidence in cohort.run({"entity": entity}).evidence:
            chunks.append(Chunk(evidence.id, evidence.source + "; https://portal.gdc.cancer.gov/",
                                evidence.text, entity, evidence.therapy_codes))
    if evidence_path:
        chunks += load_jsonl(evidence_path)
    if literature_chunks is not None:
        # Paper-inspired studies use literature, not received-treatment cohort
        # frequencies, as the source of treatment rationale.
        chunks = list(literature_chunks)
    if not chunks:
        raise ValueError("No retrievable evidence: use more training cases or supply --evidence JSONL")
    if len({c.id for c in chunks}) != len(chunks):
        raise ValueError("Evidence IDs must be unique")
    retriever = BM25Retriever(chunks)
    audit = AuditLog(audit_path)
    pipe = OncoPipeline(cfg, Featurizer(encoders), RationaleGenerator(retriever, MockLLM(), scorer=MockSupportScorer() if mock else NLIScorer(cfg.claim_scorer)), [], audit)
    pipe.fit(train).calibrate(calibration)
    pipe.cp.rng = np.random.default_rng(manifest["seed"])
    public_guidance = GuidelineSearch.from_jsonl(retriever, cfg.research.public_evidence_file)
    tools = ToolRegistry([public_guidance] + ([cohort] if literature_chunks is None else []))
    # No human-adjudicated live-agent claim calibration exists. Use exact extracts,
    # report this explicitly, and never import mock thresholds into the live agent.
    agent = RecursiveAgent(pipe, tools, llm, pseudo, AgentBudget(max_nodes=12, max_depth=1, compact_prompts=cfg.llm.compact_prompts),
                           audit, extractive_only=extractive_only)
    agent.rt_care.offline = mock
    agent.chemo_care.offline = mock
    return agent, manifest, splits


def uncertainty_report(agent, plan, manifest, *, mock):
    cp = agent.pipe.cp
    q, conditional = cp.threshold(plan.entity if agent.pipe.cfg.conformal.mondrian_by_entity else None)
    return {
        "method": "split_conformal_" + cp.score,
        "prediction_set": list(plan.conformal_set),
        "set_size": len(plan.conformal_set),
        "probabilities": {o.therapy: o.probability for o in plan.options},
        "probability_note": "Uncalibrated classifier scores for set members; not a probability of benefit.",
        "alpha": cp.alpha, "target_coverage": 1 - cp.alpha,
        "threshold": q if math.isfinite(q) else None,
        "threshold_is_infinite": not math.isfinite(q),
        "n_calibration": cp.n_calibration,
        "entity_calibration_n": cp.group_counts.get(plan.entity, 0),
        "group_conditional": conditional,
        "calibration_labels_absent_from_training": cp.n_unseen_labels,
        "label_target": "received first-line treatment combination (proxy), not optimal treatment or MTB decision",
        "scope": "semi-synthetic public-corpus experiment",
        "clinical_coverage_established": False,
        "assumptions": ["Calibration/test exchangeability and a fixed trained model are required.",
                        "All target labels must be represented by the classifier.",
                        "Source donors are disjoint; generated ages/dates do not validate clinical performance."],
        "claims": {"status": plan.claim_mode, "n_calibration": 0,
                   "coverage_established": False,
                   "note": "Only exact source extracts retained; source truth and clinical applicability need review."},
        "status": plan.status, "defer_reason": plan.defer_reason,
        "providers": {"rag": "mock" if mock else agent.pipe.cfg.llm.model,
                      "clinical_text": agent.pipe.cfg.huggingface.model
                      if agent.pipe.cfg.huggingface.enabled and not mock else "disabled"},
        "patient_encoders": [
            {"modality": e.adapter.modality, "model": e.adapter.cfg.model,
             "revision": e.adapter.cfg.revision,
             "preprocessing_version": e.adapter.cfg.preprocessing_version,
             "dimensions": e.dim}
            for e in agent.pipe.feat.encoders if isinstance(e, PatientEncoder)
        ],
        "dataset_seed": manifest["seed"],
    }


def run_experiment(dataset, out_dir, config_path=None, *, mock=False, evidence_path=None, max_cases=5):
    if max_cases < 1:
        raise ValueError("max_cases must be positive")
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise ValueError("Results directory must be empty (use a new directory)")
    cfg = Config.load(config_path)
    agent, manifest, splits = build_experiment(cfg, dataset, out / "audit.jsonl", mock=mock,
                                               evidence_path=evidence_path)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for row, bundle in splits["test"][:max_cases]:
        plan = agent.run(bundle)
        # No curated variant database in this experiment: do not render its hypotheses.
        plan.research_hypotheses = []
        careplan = plan.to_fhir()
        if not evidence_path:
            careplan["note"].append({"text": "Evidence is limited to received-treatment cohort statistics; "
                                    "no curated clinical guidelines were supplied."})
        text = careplan_to_text(careplan)
        uncertainty = uncertainty_report(agent, plan, manifest, mock=mock)
        case_out = out / row["id"]
        case_out.mkdir()
        _json(case_out / "careplan.json", careplan)
        (case_out / "narrative.txt").write_text(text, encoding="utf-8")
        _json(case_out / "uncertainty.json", uncertainty)
        _json(case_out / "radiotherapy.json", plan.radiotherapy)
        _json(case_out / "dose_uncertainty.json", plan.radiotherapy.get("uncertainty", {}))
        _json(case_out / "chemotherapy.json", plan.chemotherapy)
        _json(case_out / "drug_uncertainty.json", plan.chemotherapy.get("uncertainty", {}))
        (case_out / "chemotherapy.txt").write_text(
            "Chemotherapy discovery research\n" + json.dumps(plan.chemotherapy, indent=2) + "\n", encoding="utf-8")
        _json(case_out / "patient_encoders.json", {
            e.adapter.modality: e.report(agent.pseudo(row["id"]))
            for e in agent.pipe.feat.encoders if isinstance(e, PatientEncoder)
        })
        _json(case_out / "trace.json", {"prompt_tree": plan.prompt_tree, "tool_calls": plan.tool_calls})
        results.append({"id": row["id"], "status": plan.status,
                        "set_size": len(plan.conformal_set), "covered": row["label"] in plan.conformal_set,
                        "retained_claims": sum(len(o.claims) for o in plan.options)})
    summary = {"n_tested": len(results), "mock": mock,
               "empirical_proxy_label_coverage": sum(r["covered"] for r in results) / len(results),
               "mean_set_size": sum(r["set_size"] for r in results) / len(results),
               "deferred": sum(r["status"] == "defer" for r in results),
               "clinical_validation": False,
               "dataset_sha256": hashlib.sha256((Path(dataset) / "manifest.json").read_bytes()).hexdigest(),
               "results": results}
    _json(out / "summary.json", summary)
    return summary
