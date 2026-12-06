"""Deterministic stand-in for the LLM that follows the agent protocol. Lets the whole agent run
offline and in tests. It selects tools from tool_hints, recurses once on actionability questions,
answers extractively, and can be told to over-reach (propose therapies outside the conformal set)
or hallucinate (to exercise the validator and the claim filter)."""
from __future__ import annotations

import json

import numpy as np


def _first_sentence(text: str) -> str:
    t = text.split("] ", 1)[-1]
    return t.split(". ")[0].rstrip(".") + "."


class MockAgentLLM:
    def __init__(self, overreach: bool = False, hallucinations: list[str] | None = None,
                 hallucination_rate: float = 0.0, seed: int = 0):
        self.overreach, self.hall, self.rate = overreach, hallucinations or [], hallucination_rate
        self.rng = np.random.default_rng(seed)

    def complete_json(self, system: str, user: str) -> dict:
        p = json.loads(user.split("### TASK\n", 1)[1])
        if "available_variables" in p and "hypotheses" in p:
            return {"designs": [{"hypothesis_id": h["id"], "exposure": "biomarker_match",
                "comparator": "no matching biomarker", "outcome": "field_populated",
                "analysis": "descriptive_binary"} for h in p["hypotheses"]]}
        if "field_seeds" in p:
            rows = []
            for seed in p["field_seeds"]:
                path = seed["field"]
                target = path == "CarePlan.activity"
                rows.append({"field": path, "researchable": target,
                    "hypothesis": "Biomarker-matched synthetic cases differ in the frequency with which this synthetic field is populated." if target else "",
                    "question": "How does synthetic reference-field population vary by recorded biomarker subgroup?" if target else "",
                    "exposure": "biomarker_match" if target else "", "comparator": "no matching biomarker" if target else "",
                    "outcome": "field_populated" if target else "",
                    "rationale": "Offline fixture only; does not test clinical benefit." if target else "Structural/non-target field in this fixture."})
            return {"fields": rows}
        if "available_variables" in p and "hypotheses" in p:
            return {"designs": [{"hypothesis_id": h["id"], "exposure": "biomarker_match",
                "comparator": "no matching biomarker", "outcome": "field_populated",
                "analysis": "descriptive_binary"} for h in p["hypotheses"]]}
        if "field_prompts" in p:
            return self._fields(p)
        return self._synth(p) if "allowed_therapies" in p else self._node(p)

    def _fields(self, p: dict) -> dict:
        evidence = p.get("evidence", [])
        fields = []
        for prompt in p.get("field_prompts", []):
            path = prompt["path"]
            value, citations = None, []
            if path == "CarePlan.activity":
                value = []
                for label in p.get("allowed_therapies", []):
                    codes = set(label.split("+"))
                    match = next((e for e in evidence if codes & set(e.get("therapy_codes", []))
                                  and e.get("source_type") != "observed_treatment"), None)
                    if match:
                        quote = _first_sentence(match["text"])
                        value.append({"therapy": label, "rationale": quote, "citations": [{
                            "id": match["id"], "exact_passage": quote,
                            "rationale": "Exact source passage retained for this field."}]})
            fields.append({"path": path, "value": value, "citations": citations,
                           "rationale": "", "missing_reason": "No matching source value in this test fixture."})
        return {"fields": fields}

    def _args(self, tool: str, p: dict) -> dict | None:
        h = p["hints"]
        if tool == "guideline_search":
            return {"query": p["question"], "entity": h.get("entity")} if h.get("entity") else {"query": p["question"]}
        if tool == "actionability_lookup" and h.get("gene"):
            return {"gene": h["gene"], "alteration": h.get("hgvs_p", ""), "entity": h.get("entity")}
        if tool == "cohort_stats" and h.get("entity"):
            return {"entity": h["entity"], "stage": h.get("stage", "")}
        if tool == "trial_search" and h.get("gene"):
            return {"condition": h.get("icd10", h.get("entity")), "term": f"{h['gene']} {h.get('hgvs_p', '')}"}
        if tool == "variant_effect" and h.get("gene") and h.get("hgvs_p"):
            return {"gene": h["gene"], "hgvs_p": h["hgvs_p"]}
        return None

    def _node(self, p: dict) -> dict:
        avail = {t["name"] for t in p["tools"]}
        if p.get("step", 0) == 0:
            hints = p["tool_hints"] or ["guideline_search"]
            calls = [{"tool": t, "args": a} for t in hints if t in avail and (a := self._args(t, p)) is not None]
            subs = []
            h = p["hints"]
            if p["depth"] < p["max_depth"] and "actionable" in p["question"] and h.get("gene"):
                subs = [f"Which co-mutations or resistance mechanisms limit {h['gene']}-directed therapy in "
                        f"{h.get('entity')}?"]
            if calls or subs:
                return {"tool_calls": calls, "subprompts": subs, "claims": [], "done": False}
        claims = [{"text": _first_sentence(e["text"]), "citations": [{"id": e["id"],
                   "exact_passage": _first_sentence(e["text"]), "rationale": "Exact extract from the retrieved source."}]}
                  for e in p["evidence"][:3]]
        return {"claims": claims, "done": True}

    def _synth(self, p: dict) -> dict:
        ev = p["evidence"]
        opts = []
        for rank, lab in enumerate(p["allowed_therapies"], 1):
            codes = set(lab.split("+"))
            claims, seen = [], set()
            for e in ev:
                txt = _first_sentence(e["text"])
                if codes & set(e["therapy_codes"]) and txt not in seen:
                    seen.add(txt)
                    claims.append({"text": txt, "citations": [{"id": e["id"],
                        "exact_passage": txt, "rationale": "Exact extract from the retrieved source."}]})
            if ev:
                for h in self.hall:
                    if self.rng.random() < self.rate:
                        claims.append({"text": h, "citations": [{"id": ev[0]["id"],
                            "exact_passage": ev[0]["text"], "rationale": "Adversarial fixture."}]})
            opts.append({"therapy": lab, "rank": rank, "claims": claims[:4]})
        if self.overreach:
            extra = next((c for c in ("ST", "IM", "CH", "OP") if c not in p["allowed_therapies"]), None)
            if extra:
                opts.append({"therapy": extra, "rank": len(opts) + 1, "claims": []})
        return {"options": opts, "open_questions": []}
