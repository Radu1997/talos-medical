"""Multi-fidelity simulation environment for covalent analog design.

The environment evaluates a candidate set with a cheap oracle, escalates the top
k to an expensive physics oracle, and returns a ranked history. Oracles are
injected: a mock for tests, or adapters for Boltz, xTB and FEP in real use.
"""
from __future__ import annotations

from onkorag.core.numbers import finite_number as _finite
import math

ENV_VERSION = "physics-env-v1"


class MockOracle:
    """Deterministic oracle for tests and dry runs."""

    def __init__(self, scale=1.0):
        self.scale = scale
        self.calls = 0

    def cheap(self, smiles):
        self.calls += 1
        length = len(smiles)
        return {
            "binding_proxy": -0.5 - (length % 7) * 0.1,
            "reactivity": 2.0 + 0.5 * (length % 3),
            "physchem_ok": length % 4 != 0,
        }

    def expensive(self, smiles):
        self.calls += 1
        return {"affinity_log10_uM": -1.0 - (len(smiles) % 5) * 0.1,
                "barrier_kcal": 18.0 + (len(smiles) % 4)}


class PhysicsEnvironment:
    def __init__(self, cheap_oracle, expensive_oracle, *, top_k=3, budget=40,
                 weights=None):
        self.cheap_oracle = cheap_oracle
        self.expensive_oracle = expensive_oracle
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k must be a positive integer")
        if not isinstance(budget, int) or isinstance(budget, bool) or budget < 1:
            raise ValueError("budget must be a positive integer")
        self.top_k = top_k
        self.budget = budget
        self.weights = weights or {"binding": 0.5, "reactivity": 0.3, "physchem": 0.2}
        self.calls = 0
        self.history = []
        self._cache = {}

    def _spend(self, amount=1):
        self.calls += amount
        if self.calls > self.budget:
            raise RuntimeError("oracle budget exceeded")

    def evaluate(self, candidates):
        """Return ranked rows; cheap for all, expensive for the top k."""
        if not isinstance(candidates, list) or not candidates:
            raise ValueError("candidates must be a non-empty list")
        rows = []
        for smiles in candidates:
            if not isinstance(smiles, str) or smiles.strip() == "":
                raise ValueError("each candidate must be a non-empty SMILES string")
            if smiles in self._cache:
                rows.append(dict(self._cache[smiles]))
                continue
            self._spend()
            cheap = self.cheap_oracle.cheap(smiles)
            row = {"smiles": smiles, "cheap": cheap,
                   "reward": self._reward(cheap), "expensive": None}
            self._cache[smiles] = row
            rows.append(row)
        ranked = sorted(rows, key=lambda row: (-row["reward"], row["smiles"]))
        for row in ranked[:self.top_k]:
            if row["expensive"] is None:
                self._spend()
                row["expensive"] = self.expensive_oracle.expensive(row["smiles"])
                self._cache[row["smiles"]] = dict(row)
        ranked = sorted(rows, key=lambda row: (-self._final_reward(row), row["smiles"]))
        self.history.extend(dict(row) for row in ranked)
        return ranked

    def _reward(self, cheap):
        binding = _finite(cheap.get("binding_proxy"), "binding_proxy")
        reactivity = _finite(cheap.get("reactivity"), "reactivity")
        physchem = 1.0 if cheap.get("physchem_ok") else 0.0
        return (self.weights["binding"] * (-binding)
                + self.weights["reactivity"] * reactivity / 5.0
                + self.weights["physchem"] * physchem)

    def _final_reward(self, row):
        if row["expensive"] is None:
            return row["reward"]
        affinity = _finite(row["expensive"].get("affinity_log10_uM"), "affinity_log10_uM")
        barrier = row["expensive"].get("barrier_kcal")
        bonus = 0.0
        if isinstance(barrier, (int, float)) and not isinstance(barrier, bool) and math.isfinite(barrier):
            bonus = 0.2 * (30.0 - float(barrier)) / 30.0
        return row["reward"] + 0.5 * (-affinity) + bonus
