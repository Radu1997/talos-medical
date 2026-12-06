r"""Split conformal prediction sets over treatment labels.

Guarantee (exchangeable calibration and test cases):
    P( Y_{n+1} \in C(X_{n+1}) ) >= 1 - alpha            (marginal)
With Mondrian groups g (e.g. tumour entity) and n_g >= min_n:
    P( Y \in C(X) | G = g ) >= 1 - alpha                 (group-conditional)
Y is the *tumour-board recommendation*, so coverage means "the board's choice is in the set",
not "the set contains the best treatment".
"""
from __future__ import annotations

import math

import numpy as np


def conformal_quantile(scores: np.ndarray, alpha: float) -> float:
    n = len(scores)
    k = math.ceil((n + 1) * (1 - alpha))
    if n == 0 or k > n:
        return math.inf  # too few calibration points: return the full label set
    return float(np.sort(scores)[k - 1])


def lac_scores(probs: np.ndarray) -> np.ndarray:
    return 1.0 - probs


def aps_scores(probs: np.ndarray, u: np.ndarray) -> np.ndarray:
    order = np.argsort(-probs, axis=1, kind="stable")
    p_sorted = np.take_along_axis(probs, order, 1)
    s_sorted = np.cumsum(p_sorted, 1) - p_sorted + u[:, None] * p_sorted
    out = np.empty_like(probs)
    np.put_along_axis(out, order, s_sorted, 1)
    return out


class SplitConformal:
    def __init__(self, alpha: float = 0.1, score: str = "aps", min_group_n: int = 30, seed: int = 0):
        assert score in ("aps", "lac")
        self.alpha, self.score, self.min_n = alpha, score, min_group_n
        self.rng = np.random.default_rng(seed)
        self.q_global = math.inf
        self.q_group: dict[str, float] = {}
        self.n_calibration = 0
        self.n_unseen_labels = 0
        self.group_counts: dict[str, int] = {}

    def _all_scores(self, probs: np.ndarray) -> np.ndarray:
        if self.score == "lac":
            return lac_scores(probs)
        return aps_scores(probs, self.rng.uniform(size=len(probs)))

    def calibrate(self, probs: np.ndarray, y_idx: np.ndarray, groups: list[str] | None = None):
        self.n_calibration = len(y_idx)
        self.n_unseen_labels = int(np.sum(np.asarray(y_idx) < 0))
        self.group_counts = {}
        S = self._all_scores(probs)
        s = np.where(y_idx >= 0, S[np.arange(len(S)), np.clip(y_idx, 0, None)], np.inf)
        self.q_global = conformal_quantile(s, self.alpha)
        self.q_group = {}
        if groups is not None:
            g = np.asarray(groups)
            for key in np.unique(g):
                sg = s[g == key]
                self.group_counts[str(key)] = len(sg)
                if len(sg) >= self.min_n:
                    self.q_group[str(key)] = conformal_quantile(sg, self.alpha)
        return self

    def threshold(self, group: str | None) -> tuple[float, bool]:
        """Returns (q, group_conditional_guarantee_holds)."""
        if group is not None and group in self.q_group:
            return self.q_group[group], True
        return self.q_global, False

    def predict_sets(self, probs: np.ndarray, groups: list[str] | None = None) -> list[np.ndarray]:
        S = self._all_scores(probs)
        out = []
        for i in range(len(S)):
            q, _ = self.threshold(None if groups is None else groups[i])
            out.append(np.flatnonzero(S[i] <= q))
        return out
