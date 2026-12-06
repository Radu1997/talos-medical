"""Offline end-to-end run of the agent on synthetic MII-shaped bundles."""
from __future__ import annotations

import os
import tempfile

import numpy as np

import onkorag.data.fixtures as synth
from onkorag.core.config import Config
from onkorag.encoders.genomics import ActionabilityEncoder
from onkorag.fhir.parser import parse_bundle
from onkorag.model.features import Featurizer
from onkorag.planning.pipeline import OncoPipeline
from onkorag.privacy.audit import AuditLog
from onkorag.privacy.egress import EgressPolicy
from onkorag.privacy.pseudonym import Pseudonymizer
from onkorag.rag.entailment import MockSupportScorer, NLIScorer
from onkorag.rag.generator import RationaleGenerator
from onkorag.rag.llm import MockLLM, OpenAICompatibleLLM
from onkorag.rag.retriever import BM25Retriever
from onkorag.agent.core import AgentBudget, RecursiveAgent
from onkorag.agent.mock import MockAgentLLM
from onkorag.agent.tools import ActionabilityLookup, CohortStats, GuidelineSearch, ToolRegistry, TrialSearch, VariantEffect


def build_agent(cfg: Config, train_bundles, cal_bundles, llm=None, budget: AgentBudget | None = None):
    pseudo = Pseudonymizer(os.environ.get(cfg.privacy.pseudonym_key_env, "x" * 32 + "demo-key").encode())
    parse = lambda b: parse_bundle(b, pseudo(b["entry"][0]["resource"]["id"]))  # noqa: E731
    train, cal = [parse(b) for b in train_bundles], [parse(b) for b in cal_bundles]
    rules, retr = synth.rules(), BM25Retriever(synth.corpus())
    audit = AuditLog(os.path.join(tempfile.gettempdir(), "onkorag_agent_audit.jsonl"))
    pipe = OncoPipeline(cfg, Featurizer([ActionabilityEncoder(rules)]), RationaleGenerator(retr, MockLLM(), scorer=MockSupportScorer() if isinstance(llm, MockAgentLLM) else NLIScorer(cfg.claim_scorer)),
                        rules, audit).fit(train).calibrate(cal)
    egress = EgressPolicy(cfg.privacy.egress_allowlist)
    tools = ToolRegistry([GuidelineSearch(retr), ActionabilityLookup(rules),
                          CohortStats(train, "synthetic reference"), TrialSearch(egress), VariantEffect(None)])
    if llm is None:
        llm = OpenAICompatibleLLM(cfg.llm.base_url, cfg.llm.model, egress, cfg.llm.temperature,
                                 cfg.llm.timeout, cfg.llm.token(),
                                 min_interval_seconds=cfg.llm.min_interval_seconds, max_tokens=cfg.llm.max_tokens,
                                 chat_template_kwargs=cfg.llm.chat_template_kwargs)
    return RecursiveAgent(pipe, tools, llm, pseudo,
                          budget or AgentBudget(compact_prompts=cfg.llm.compact_prompts), audit), pseudo


def agent_demo(cfg_path: str | None = None, n: int = 1600, n_test: int = 150, seed: int = 0) -> dict:
    cfg = Config.load(cfg_path)
    recs = synth.records(n, seed)
    bundles = [b for _, b, _ in recs]
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(bundles))
    a, b, c = int(0.5 * n), int(0.75 * n), int(0.9 * n)
    tr, ca, cc, te = ([bundles[i] for i in idx[s]] for s in
                      (slice(0, a), slice(a, b), slice(b, c), slice(c, c + n_test)))
    llm = MockAgentLLM(overreach=True, hallucinations=synth.HALLUCINATIONS, hallucination_rate=0.15, seed=seed)
    agent, pseudo = build_agent(cfg, tr, ca, llm)

    # claim-filter calibration ON THE AGENT ITSELF (annotator = knows which claims were injected)
    ann = [ex for bnd in cc if (ex := agent.calibration_example(
        bnd, lambda text, cites: text not in synth.HALLUCINATIONS)) is not None]
    agent.pipe.calibrate_claims(ann)

    hits, sizes, nodes, calls, depth2, bad_reports, drafts, dropped, plans = [], [], [], [], 0, 0, 0, 0, []
    for bnd in te:
        truth = parse_bundle(bnd, "x").board_label
        plan = agent.run(bnd)
        plans.append(plan)
        labels = [o.therapy for o in plan.options]
        hits.append(truth in labels)
        sizes.append(len(labels))
        nodes.append(len(plan.prompt_tree))
        calls.append(len(plan.tool_calls))
        depth2 += any(n["depth"] >= 1 for n in plan.prompt_tree)
        dropped += len(plan.dropped_options)
        if plan.status == "draft":
            drafts += 1
            bad_reports += any(c.text in synth.HALLUCINATIONS for o in plan.options for c in o.claims)
    ex = next((p for p in plans if p.status == "draft" and any(n["depth"] >= 1 for n in p.prompt_tree)), plans[0])
    exd = ex.to_dict()
    exd["prompt_tree"] = exd["prompt_tree"][:8]
    exd["tool_calls"] = exd["tool_calls"][:6]
    return {
        "split_train_calsets_calclaims_test": [len(tr), len(ca), len(cc), len(te)],
        "claim_calibration_examples": len(ann),
        "target_option_coverage": 1 - cfg.conformal.alpha_treatment,
        "option_coverage": round(float(np.mean(hits)), 3),
        "mean_options": round(float(np.mean(sizes)), 2),
        "deferred": len(te) - drafts,
        "target_plans_fully_supported": 1 - cfg.conformal.alpha_claims,
        "plans_fully_supported": round(1 - bad_reports / max(drafts, 1), 3),
        "joint_lower_bound": round(1 - cfg.conformal.alpha_treatment - cfg.conformal.alpha_claims, 2),
        "out_of_set_proposals_dropped": dropped,
        "mean_prompt_nodes": round(float(np.mean(nodes)), 1),
        "mean_tool_calls": round(float(np.mean(calls)), 1),
        "plans_with_recursion": depth2,
        "tools_offered": sorted(agent.tools.tools), "tools_offline": agent.tools.offline,
        "example_plan": exd,
    }
