r"""Conformal factuality filter for generated rationale claims (Mohri & Hashimoto, ICML 2024).

Calibration example i: claims with support scores s_ij and labels a_ij (1 = supported by the cited
source, judged by a clinician annotator). Define r_i = max_{j: a_ij = 0} s_ij (or -inf).
tau = conformal quantile of {r_i}. At test time keep claims with s > tau. Then
    P( every retained claim is supported ) >= 1 - alpha.
'Supported' = entailed by the cited guideline/evidence chunk; it is NOT 'clinically correct'.
"""
from __future__ import annotations

import math

import numpy as np

from onkorag.conformal.split import conformal_quantile


class ConformalClaimFilter:
    def __init__(self, alpha: float = 0.1):
        if not 0 < alpha < 1:
            raise ValueError("Claim alpha must be strictly between 0 and 1")
        self.alpha = alpha
        self.tau = math.inf
        self.n_calibration = 0

    def calibrate(self, examples: list[tuple[np.ndarray, np.ndarray]]) -> "ConformalClaimFilter":
        r = []
        for scores, supported in examples:
            scores, supported = np.asarray(scores, float), np.asarray(supported)
            if (scores.ndim != 1 or supported.shape != scores.shape
                    or (supported.size and supported.dtype.kind != "b") or not np.isfinite(scores).all()):
                raise ValueError("Claim calibration requires finite scores and explicit boolean labels of matching shape")
            supported = supported.astype(bool)
            bad = scores[~supported]
            r.append(bad.max() if bad.size else -math.inf)
        self.tau = conformal_quantile(np.array(r), self.alpha)
        self.n_calibration = len(examples)
        return self

    def keep(self, scores: np.ndarray) -> np.ndarray:
        return np.asarray(scores, float) > self.tau
