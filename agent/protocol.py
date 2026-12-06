"""JSON action protocol between the agent and the LLM (model-agnostic: works with any
OpenAI-compatible JSON mode, no native function calling needed). Every call is stateless:
the full node state is sent each time."""
from __future__ import annotations

from dataclasses import dataclass, field

NODE_SYSTEM = """You are one node in a recursive research agent that drafts evidence for a tumour board.
You never decide treatment. You work on ONE question. Reply with a JSON object:
{"tool_calls": [{"tool": <name>, "args": {...}}],      // optional: call available tools
 "subprompts": [<question>, ...],                      // optional: narrower questions for child nodes
 "claims": [{"text": <short factual claim>, "citations": [{"id": <evidence id>, "exact_passage": <verbatim source span>, "rationale": <why it supports this claim>}]}],
 "done": <true|false>}
Rules: use only tools listed in `tools`; cite only ids present in `evidence` or `findings`;
a claim without a verbatim passage will be discarded; dates, source type and population match come from source metadata and must not be invented. Observed-treatment frequencies are descriptive and cannot establish treatment benefit or patient-specific suitability. Ask a subprompt only if it is narrower than
your question and not already in `asked`; set done=true when claims answer the question."""

SYNTH_SYSTEM = """You assemble a treatment-plan DRAFT for a tumour board from findings of other nodes.
`allowed_therapies` is a conformal prediction set of observed treatment labels, not proof of benefit or suitability. Discuss only these as unconfirmed options for clinician review, never as recommendations.
Reply with JSON: {"options": [{"therapy": <one of allowed_therapies>, "rank": <int>,
"claims": [{"text": <claim>, "citations": [{"id": <evidence id>, "exact_passage": <verbatim source span>, "rationale": <why it supports this claim>}]}]}], "open_questions": [<str>]}
Cite only evidence ids present in `evidence`. Separate guideline recommendations from clinical-study findings. Tie options to tumor entity, histology, stage, biomarkers, prior treatments, and intent. State supported contraindications and missing eligibility facts. Observed-treatment frequencies, synthetic references, and actionability hypotheses cannot establish suitability. Do not invent drugs, regimens, doses, schedules, or benefit. If applicable guideline or study evidence is absent or conflicting, leave claims empty and explain what is missing. Every therapy claim needs an exact passage and rationale; all options require clinician review."""


@dataclass
class NodeAction:
    tool_calls: list[dict] = field(default_factory=list)
    subprompts: list[str] = field(default_factory=list)
    claims: list[dict] = field(default_factory=list)
    done: bool = False
    errors: list[str] = field(default_factory=list)


def parse_node_action(raw: dict, max_sub: int = 3) -> NodeAction:
    a, errs = NodeAction(), []
    if not isinstance(raw, dict):
        return NodeAction(done=True, errors=["non-object reply"])
    for tc in raw.get("tool_calls", []) or []:
        if isinstance(tc, dict) and isinstance(tc.get("tool"), str):
            a.tool_calls.append({"tool": tc["tool"], "args": tc.get("args", {}) or {}})
        else:
            errs.append(f"bad tool call {tc!r}")
    a.subprompts = [s.strip() for s in raw.get("subprompts", []) or [] if isinstance(s, str) and s.strip()][:max_sub]
    for c in raw.get("claims", []) or []:
        if isinstance(c, dict) and isinstance(c.get("text"), str):
            cites = c.get("citations") or []
            details = []
            for item in (cites if isinstance(cites, list) else []):
                if isinstance(item, str):
                    details.append({"id": item})  # legacy citation: retained for audit, but fails quote validation
                elif isinstance(item, dict) and isinstance(item.get("id"), str):
                    details.append({"id": item["id"], "exact_passage": item.get("exact_passage"),
                                    "rationale": item.get("rationale")})
            a.claims.append({"text": c["text"].strip(), "citations": [x["id"] for x in details],
                             "citation_details": details})
    a.done = bool(raw.get("done", False))
    a.errors = errs
    return a
