r"""Anytime-valid deployment monitor for coverage (testing by betting).

H0: for every t, E[Z_t | F_{t-1}] <= alpha_0, with Z_t = 1{board label not in set}.
Wealth for bet lambda in [0, 1/alpha_0):  W_t(l) = prod_s (1 + l (Z_s - alpha_0)) is a
nonnegative supermartingale under H0; a uniform mixture over a lambda grid is too.
Ville: P_H0( sup_t E_t >= 1/delta ) <= delta  -> raise an alarm, re-calibrate, review.

Note: conditional on a fixed calibration set the realised miscoverage is Beta-distributed around
alpha, so choose alpha_0 slightly above alpha (e.g. alpha + 0.03) to avoid alarms caused purely by
calibration-set luck.
"""
from __future__ import annotations

import numpy as np


class CoverageEProcess:
    def __init__(self, alpha0: float, delta: float = 0.01, lambdas: np.ndarray | None = None):
        self.a0, self.delta = alpha0, delta
        self.lams = lambdas if lambdas is not None else np.linspace(0.05, 0.95, 10) / alpha0 * 0.5
        assert np.all(self.lams < 1 / alpha0)
        self.logw = np.zeros_like(self.lams, dtype=float)
        self.t = 0

    def update(self, miscovered: bool) -> float:
        z = 1.0 if miscovered else 0.0
        self.logw += np.log1p(self.lams * (z - self.a0))
        self.t += 1
        return self.e_value

    @property
    def e_value(self) -> float:
        m = self.logw.max()
        return float(np.exp(m) * np.mean(np.exp(self.logw - m)))

    @property
    def alarm(self) -> bool:
        return self.e_value >= 1 / self.delta
