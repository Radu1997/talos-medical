"""Two-domain RAG REINFORCE policy: peer-cohort selection and the full FHIR entity graph."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


COHORT_ACTIONS = {
    "balanced": "Select same-tumour peers by balanced histology, stage, and biomarker overlap.",
    "biomarker_priority": "Prioritize same-tumour peers by exact biomarker and genomic alteration overlap.",
    "stage_histology_priority": "Prioritize same-tumour peers by stage and histology, using biomarkers as a tie-breaker.",
    "broad_same_tumour": "Search broadly within the tumour code, then rerank by all recorded patient attributes.",
}

GRAPH_ACTIONS = {
    "biomarker_chains": "Traverse every FHIR resource node, prioritizing biomarker Observations and their referenced pathology, specimen, and genomic nodes.",
    "pathology_genomics": "Traverse every FHIR resource node, prioritizing DiagnosticReport, Specimen, MolecularSequence, and linked Observation nodes.",
    "therapy_timeline": "Traverse every FHIR resource node, prioritizing Condition, Encounter, Procedure, Medication, and their temporal/reference links.",
    "all_entity_graph": "Traverse all FHIR resource nodes and reference edges with balanced priority across entity types.",
}


EDGE_PRIORITIES = {
    "biomarker_chains": {
        "derivedfrom": 2.0,
        "specimen": 2.0,
        "hasmember": 1.6,
        "result": 1.6,
        "subject": 1.2,
        "encounter": 1.1,
        "same_code": 1.3,
    },
    "pathology_genomics": {
        "derivedfrom": 2.0,
        "specimen": 2.0,
        "hasmember": 1.8,
        "result": 1.8,
        "basedon": 1.5,
        "subject": 1.1,
        "same_code": 1.5,
    },
    "therapy_timeline": {
        "reasonreference": 1.7,
        "basedon": 1.7,
        "partof": 1.5,
        "encounter": 1.8,
        "subject": 1.2,
        "same_code": 1.0,
    },
    "all_entity_graph": {},
}


class FHIRPatientGraph:
    """Graph containing every Bundle entry as a node and FHIR references as typed edges."""

    def __init__(self, bundle: dict):
        self.nodes: dict[str, dict] = {}
        self.edges: list[dict] = []
        self._resource_key: dict[tuple[str, str], str] = {}
        for index, entry in enumerate(bundle.get("entry", [])):
            resource = entry.get("resource", {}) if isinstance(entry, dict) else {}
            if not isinstance(resource, dict) or not resource.get("resourceType"):
                continue
            kind = resource["resourceType"]
            rid = str(resource.get("id") or f"entry-{index}")
            key = f"{kind}/{rid}"
            self._resource_key[(kind, rid)] = key
            codings = []
            values = []

            def walk(value, path=""):
                if isinstance(value, dict):
                    for k, v in value.items():
                        next_path = f"{path}.{k}" if path else k
                        if k == "coding" and isinstance(v, list):
                            for c in v:
                                if isinstance(c, dict):
                                    token = c.get("code") or c.get("display")
                                    if token:
                                        codings.append(str(token))
                        elif k in {
                            "text",
                            "valueString",
                            "valueCode",
                            "valueBoolean",
                            "valueInteger",
                            "valueDecimal",
                            "valueQuantity",
                        }:
                            if isinstance(v, (str, int, float, bool)):
                                values.append(f"{next_path}={v}")
                            elif isinstance(v, dict):
                                values.append(f"{next_path}={v.get('value', '')} {v.get('unit', '')}".strip())
                        if k == "reference" and isinstance(v, str):
                            self.edges.append(
                                {"source": key, "reference": v, "edge_type": path.casefold() or "reference"}
                            )
                        walk(v, next_path)
                elif isinstance(value, list):
                    for v in value:
                        walk(v, path)

            walk(resource)
            profiles = resource.get("meta", {}).get("profile", [])
            self.nodes[key] = {
                "key": key,
                "resource_type": kind,
                "codes": sorted(set(codings))[:16],
                "summary": "; ".join(values[:12])[:800],
                "profiles": profiles[:8] if isinstance(profiles, list) else [],
                "date": resource.get("effectiveDateTime")
                or resource.get("issued")
                or resource.get("recorded")
                or resource.get("authoredOn"),
            }
        resolved = []
        for edge in self.edges:
            target = edge["reference"].split("/")
            if len(target) >= 2:
                node = self._resource_key.get((target[-2], target[-1]))
                if node:
                    resolved.append(
                        {"source": edge["source"], "target": node, "edge_type": edge["edge_type"]}
                    )
        self.edges = resolved
        # Connect resources with shared coding terms so code-bearing biomarker/pathology entities
        # form an analyzable graph even when the source Bundle omits explicit references.
        by_code: dict[str, list[str]] = {}
        for key, node in self.nodes.items():
            for code in node["codes"]:
                by_code.setdefault(code.casefold(), []).append(key)
        for members in by_code.values():
            if 1 < len(members) <= 30:
                for i, source in enumerate(members):
                    for target in members[i + 1 :]:
                        self.edges.append({"source": source, "target": target, "edge_type": "same_code"})
        self.adjacency: dict[str, list[dict]] = {key: [] for key in self.nodes}
        for edge in self.edges:
            self.adjacency[edge["source"]].append(edge)
            self.adjacency[edge["target"]].append(
                {**edge, "source": edge["target"], "target": edge["source"]}
            )

    def ranked_nodes(self, strategy: str, *, limit: int = 30) -> list[dict]:
        priority = EDGE_PRIORITIES.get(strategy, {})
        kind_priorities = {
            "biomarker_chains": {
                "Observation": 3,
                "MolecularSequence": 3,
                "DiagnosticReport": 2,
                "Specimen": 2,
                "Condition": 1.5,
            },
            "pathology_genomics": {
                "DiagnosticReport": 3,
                "Specimen": 3,
                "MolecularSequence": 3,
                "Observation": 2,
                "Condition": 1.5,
            },
            "therapy_timeline": {
                "Procedure": 3,
                "MedicationStatement": 3,
                "MedicationRequest": 3,
                "Condition": 2,
                "Encounter": 2,
            },
            "all_entity_graph": {},
        }.get(strategy, {})
        scored = []
        for key, node in self.nodes.items():
            degree = self.adjacency.get(key, [])
            edge_score = sum(priority.get(edge["edge_type"].split(".")[-1], 1.0) for edge in degree)
            score = kind_priorities.get(node["resource_type"], 1.0) + min(3.0, edge_score * 0.15)
            scored.append(
                (
                    score,
                    key,
                    {
                        **node,
                        "edge_types": sorted({e["edge_type"] for e in degree}),
                        "neighbors": [e["target"] for e in degree[:8]],
                    },
                )
            )
        scored.sort(key=lambda row: (-row[0], row[1]))
        return [row[2] for row in scored[:limit]]


QUESTION_ACTIONS = {
    "eligibility_gaps": "Ask which patient eligibility findings are met, contradicted, or missing and which source resolves the gap.",
    "compare_options": "Ask a falsifiable comparative question with exposure, comparator, measured endpoint and time horizon; distinguish field completeness from benefit.",
    "seek_counterevidence": "Seek contradictory evidence and contraindications before accepting the proposed field value.",
    "resolve_missing_evidence": "Ask the smallest targeted question needed to resolve this field; identify unavailable endpoints rather than inventing them.",
}


class RAGQuestionPolicy:
    """Three independent REINFORCE heads; this adapts RAG actions, not LLM parameters."""

    SCHEMA = "onkorag.rag-question-policy/v3"
    DOMAINS = {
        "cohort_selection": list(COHORT_ACTIONS),
        "biomarker_fhir_graph": list(GRAPH_ACTIONS),
        "hypothesis_framing": list(QUESTION_ACTIONS),
    }
    STRATEGY_TEXT = {**COHORT_ACTIONS, **GRAPH_ACTIONS, **QUESTION_ACTIONS}

    def __init__(self, *, learning_rate: float = 0.03, baseline_rate: float = 0.1, seed: int = 20261020):
        if not 0 < learning_rate <= 1 or not 0 < baseline_rate <= 1:
            raise ValueError("Invalid RAG policy-gradient settings")
        self.feature_names = [
            "bias",
            "patient_state_completeness",
            "biomarker_count_scaled",
            "graph_node_count_scaled",
        ]
        self.weights = {
            domain: np.zeros((len(self.feature_names), len(actions)), dtype=np.float64)
            for domain, actions in self.DOMAINS.items()
        }
        self.baselines = {domain: 0.5 for domain in self.DOMAINS}
        self.learning_rate, self.baseline_rate = learning_rate, baseline_rate
        self.rng = np.random.default_rng(seed)
        self.pending: dict[str, dict] = {}
        self.history: list[dict] = []
        from .field_policy import FieldActionPolicy

        self.field_policy = FieldActionPolicy(learning_rate=learning_rate, seed=seed)

    def features(self, completeness: float, biomarker_count: int, graph_node_count: int) -> np.ndarray:
        return np.asarray(
            [
                1.0,
                float(np.clip(completeness, 0, 1)),
                min(max(int(biomarker_count), 0), 50) / 50.0,
                min(max(int(graph_node_count), 0), 500) / 500.0,
            ],
            dtype=np.float64,
        )

    def choose(self, domain: str, features: np.ndarray, *, training: bool = True) -> dict:
        if domain not in self.DOMAINS or features.shape != (len(self.feature_names),):
            raise ValueError("Unknown RAG policy domain or invalid context")
        logits = np.clip(features @ self.weights[domain], -20, 20)
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()
        action_index = (
            int(self.rng.choice(len(self.DOMAINS[domain]), p=probs)) if training else int(np.argmax(probs))
        )
        action = self.DOMAINS[domain][action_index]
        choice = {
            "action": action,
            "guidance": self.STRATEGY_TEXT[action],
            "probability": float(probs[action_index]),
            "probabilities": probs.tolist(),
            "features": features.tolist(),
        }
        if training:
            self.pending[domain] = choice
        return choice

    def update(self, rewards: dict[str, float], *, reward_formula: str) -> dict:
        updates = {}
        for domain, reward in rewards.items():
            if domain not in self.pending:
                continue
            reward = float(np.clip(reward, 0, 1))
            selected = self.pending.pop(domain)
            probs = np.asarray(selected["probabilities"], dtype=np.float64)
            action_index = self.DOMAINS[domain].index(selected["action"])
            grad = -probs
            grad[action_index] += 1.0
            advantage = reward - self.baselines[domain]
            self.weights[domain] += (
                self.learning_rate
                * advantage
                * np.outer(np.asarray(selected["features"], dtype=np.float64), grad)
            )
            self.baselines[domain] = (1 - self.baseline_rate) * self.baselines[
                domain
            ] + self.baseline_rate * reward
            updates[domain] = {
                "action": selected["action"],
                "reward": reward,
                "baseline": self.baselines[domain],
                "advantage": advantage,
            }
        event = {
            "update": len(self.history) + 1,
            "algorithm": "three-head REINFORCE with running baselines",
            "domains": updates,
            "reward_formula": reward_formula,
            "weight_scope": "RAG cohort-selection and FHIR graph traversal policies; hosted LLM weights unchanged",
        }
        self.history.append(event)
        return event

    def state(self) -> dict:
        return {
            "field_policy": self.field_policy.state(),
            "schema": self.SCHEMA,
            "domains": {k: list(v) for k, v in self.DOMAINS.items()},
            "feature_names": list(self.feature_names),
            "weights": {name: values.tolist() for name, values in self.weights.items()},
            "baselines": dict(self.baselines),
            "learning_rate": self.learning_rate,
            "baseline_rate": self.baseline_rate,
            "history": list(self.history),
            "reward_formula": self.history[-1]["reward_formula"]
            if self.history
            else "outcome-driven evaluator required",
        }

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        from .atomic_io import write_json

        write_json(target, self.state())

    @classmethod
    def from_state(cls, state: dict) -> "RAGQuestionPolicy":
        if state.get("schema") == "onkorag.rag-question-policy/v2":
            import copy

            state = copy.deepcopy(state)
            state["schema"] = cls.SCHEMA
            state["domains"]["hypothesis_framing"] = list(QUESTION_ACTIONS)
            state["weights"]["hypothesis_framing"] = np.zeros((4, 4)).tolist()
            state["baselines"]["hypothesis_framing"] = 0.5
        if state.get("schema") != cls.SCHEMA or state.get("domains") != cls.DOMAINS:
            raise ValueError("Unsupported RAG question policy artifact")
        obj = cls(learning_rate=float(state["learning_rate"]), baseline_rate=float(state["baseline_rate"]))
        if state.get("feature_names") != obj.feature_names:
            raise ValueError("RAG question policy feature names do not match")
        for domain, values in state["weights"].items():
            arr = np.asarray(values, dtype=np.float64)
            if (
                domain not in obj.weights
                or arr.shape != obj.weights[domain].shape
                or not np.isfinite(arr).all()
            ):
                raise ValueError("RAG question policy weights are invalid")
            obj.weights[domain] = arr
        obj.baselines = {k: float(v) for k, v in state["baselines"].items()}
        obj.history = list(state.get("history", []))
        if state.get("field_policy"):
            from .field_policy import FieldActionPolicy

            obj.field_policy = FieldActionPolicy.restore(state["field_policy"])
        return obj
