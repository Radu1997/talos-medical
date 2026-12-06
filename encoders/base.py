"""Define the common modality encoder interface."""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from onkorag.core.domain import PatientCase


class ModalityEncoder(ABC):
    """Maps one modality of a case to a fixed-length vector. Missing modality -> zeros + mask bit."""
    name: str
    dim: int

    @abstractmethod
    def available(self, case: PatientCase) -> bool: ...

    @abstractmethod
    def _encode(self, case: PatientCase) -> np.ndarray: ...

    def encode(self, case: PatientCase) -> np.ndarray:
        if not self.available(case):
            return np.zeros(self.dim + 1)
        v = np.asarray(self._encode(case), dtype=float).ravel()
        assert v.shape == (self.dim,), f"{self.name}: expected {self.dim}, got {v.shape}"
        return np.concatenate([v, [1.0]])  # last entry = 'modality present'
