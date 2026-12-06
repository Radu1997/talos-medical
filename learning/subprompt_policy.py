"""Learn a field-prompt routing policy from paired synthetic CarePlan field targets.

This policy orders the existing root/activity/therapy prompts. It does not update
LLM parameters and does not decide whether a clinical statement is true.
"""
from __future__ import annotations

import numpy as np


class SubpromptPolicy:
    def __init__(self, feature_names: list[str], prompt_paths: list[str]):
        if not feature_names or not prompt_paths or len(set(prompt_paths)) != len(prompt_paths):
            raise ValueError("Feature and unique prompt path names are required")
        self.feature_names = list(feature_names)
        self.prompt_paths = list(prompt_paths)
        self.weights = np.zeros((len(feature_names), len(prompt_paths)), dtype=np.float32)
        self.bias = np.full(len(prompt_paths), 0.5, dtype=np.float32)
        self.history: list[dict] = []

    def fit(self, X, targets, *, epochs=12, learning_rate=0.035,
            fill_reward=2.5, sample_weight=None, seed=20261018):
        X = np.asarray(X, dtype=np.float32)
        Y = np.asarray(targets, dtype=np.float32)
        if X.ndim != 2 or Y.shape != (X.shape[0], len(self.prompt_paths)):
            raise ValueError("Subprompt training matrices do not match configured features/fields")
        if X.shape[1] != len(self.feature_names) or not np.isfinite(X).all() or not np.isfinite(Y).all():
            raise ValueError("Invalid subprompt training values")
        if ((Y < 0) | (Y > 1)).any() or epochs < 1 or learning_rate <= 0 or fill_reward < 1:
            raise ValueError("Invalid subprompt policy settings")
        sample_weight = np.ones(len(X), dtype=np.float32) if sample_weight is None else np.asarray(sample_weight, dtype=np.float32)
        if sample_weight.shape != (len(X),) or not np.isfinite(sample_weight).all() or (sample_weight < 0).any():
            raise ValueError("Invalid donor weights")

        self.weights.fill(0)
        self.bias.fill(0.5)
        self.history = []
        rng = np.random.default_rng(seed)
        for epoch in range(epochs):
            for i in rng.permutation(len(X)):
                pred = np.clip(X[i] @ self.weights + self.bias, 0, 1)
                error = Y[i] - pred
                scale = np.where(Y[i] > 0, fill_reward, 1.0)
                grad = (2.0 * scale * error * sample_weight[i]).astype(np.float32)
                self.weights += learning_rate * np.outer(X[i], grad)
                self.bias += learning_rate * grad
            scores = self.predict_scores(X)
            pred = scores >= 0.5
            positive = Y >= 0.5
            recall = float((pred & positive).sum() / max(1, positive.sum()))
            precision = float((pred & positive).sum() / max(1, pred.sum()))
            self.history.append({
                "epoch": epoch + 1,
                "weighted_brier_loss": float(np.mean((scores - Y) ** 2)),
                "prompt_field_precision": precision,
                "prompt_field_recall": recall,
                "updated_edge_count": int(np.count_nonzero(self.weights)),
            })
        return self

    def predict_scores(self, X):
        X = np.asarray(X, dtype=np.float32)
        if X.ndim != 2 or X.shape[1] != len(self.feature_names) or not np.isfinite(X).all():
            raise ValueError("Invalid subprompt inference matrix")
        return np.clip(X @ self.weights + self.bias, 0, 1)

    def state(self):
        return {
            "schema": "onkorag.subprompt-policy/v1",
            "feature_names": self.feature_names,
            "prompt_paths": self.prompt_paths,
            "weights": self.weights.tolist(),
            "bias": self.bias.tolist(),
            "history": self.history,
            "weight_scope": "field-prompt priority only; hosted LLM weights unchanged",
        }

    @classmethod
    def from_state(cls, state):
        """Restore a validated policy artifact for inference-time prompt ordering."""
        if state.get("schema") != "onkorag.subprompt-policy/v1":
            raise ValueError("Unsupported subprompt policy artifact")
        policy = cls(state.get("feature_names", []), state.get("prompt_paths", []))
        weights = np.asarray(state.get("weights"), dtype=np.float32)
        bias = np.asarray(state.get("bias"), dtype=np.float32)
        if weights.shape != policy.weights.shape or bias.shape != policy.bias.shape:
            raise ValueError("Subprompt policy parameter shapes do not match its names")
        if not np.isfinite(weights).all() or not np.isfinite(bias).all():
            raise ValueError("Subprompt policy contains non-finite parameters")
        policy.weights = weights
        policy.bias = bias
        policy.history = list(state.get("history", []))
        return policy
