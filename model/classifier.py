"""Tree-ensemble proxy classifier for observed treatment combinations.

This model is a candidate-label helper for split conformal prediction; it does not train,
update, or stand in for the care-plan language model, and predicts received-treatment labels
rather than treatment benefit or clinical appropriateness.
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier


class TreatmentClassifier:
    def __init__(self, n_estimators: int = 300, random_state: int = 0):
        self.model = ExtraTreesClassifier(n_estimators=n_estimators, min_samples_leaf=1,
                                          class_weight=None, random_state=random_state,
                                          n_jobs=-1)
        self.classes_: list[str] = []

    def fit(self, X: np.ndarray, labels: list[str]) -> "TreatmentClassifier":
        self.model.fit(X, labels)
        self.classes_ = list(self.model.classes_)
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return self.model.predict_proba(X)

    def index(self, labels: list[str]) -> np.ndarray:
        """Label -> column index; unseen labels map to -1 (always miscovered: honest accounting)."""
        lut = {c: i for i, c in enumerate(self.classes_)}
        return np.array([lut.get(l, -1) for l in labels])
