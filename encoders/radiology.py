"""Radiology. Two parts:

1. DTIFeatures (implemented, numpy only): FA / MD statistics inside a tumour mask and a
   peritumoral ring from a diffusion-tensor field. Relevant mainly for neuro-oncology
   (tract-sparing surgery / RT planning), not for systemic-therapy choice.
2. Volume3DFMEncoder: hook for a 3D foundation model (e.g. a brain-MRI or CT FM). Model-agnostic.

fMRI is intentionally not featurised: it is used for pre-surgical eloquent-cortex mapping,
not as a treatment-selection signal, and has no MII representation.
"""
from __future__ import annotations

from typing import Callable, Protocol

import numpy as np

from onkorag.core.domain import PatientCase
from onkorag.encoders.base import ModalityEncoder


def fa_md(tensor_field: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """tensor_field: (..., 3, 3) symmetric. Returns fractional anisotropy and mean diffusivity."""
    ev = np.linalg.eigvalsh(tensor_field)            # (..., 3)
    ev = np.clip(ev, 0, None)
    md = ev.mean(-1)
    num = np.sqrt(((ev - md[..., None]) ** 2).sum(-1))
    den = np.sqrt((ev ** 2).sum(-1))
    fa = np.sqrt(1.5) * np.divide(num, den, out=np.zeros_like(num), where=den > 0)
    return fa, md


def ring(mask: np.ndarray, width: int = 3) -> np.ndarray:
    """Peritumoral ring via repeated 6-neighbour dilation (no scipy dependency)."""
    m = mask.astype(bool)
    d = m.copy()
    for _ in range(width):
        nd = d.copy()
        for ax in range(3):
            nd |= np.roll(d, 1, ax) | np.roll(d, -1, ax)
        d = nd
    return d & ~m


class DTISource(Protocol):
    def load(self, case: PatientCase) -> tuple[np.ndarray, np.ndarray]: ...  # (X,Y,Z,3,3), mask (X,Y,Z)


class DTIFeatures(ModalityEncoder):
    name = "dti"
    dim = 8

    def __init__(self, source: DTISource):
        self.src = source

    def available(self, case: PatientCase) -> bool:
        return any(i.modality == "MR" and (i.description or "").upper().startswith("DTI") for i in case.imaging)

    def _encode(self, case: PatientCase) -> np.ndarray:
        tensors, mask = self.src.load(case)
        fa, md = fa_md(tensors)
        out = []
        for region in (mask.astype(bool), ring(mask)):
            out += [fa[region].mean(), fa[region].std(), md[region].mean(), md[region].std()]
        return np.nan_to_num(np.array(out))


class VolumeSource(Protocol):
    def load(self, case: PatientCase, description: str) -> np.ndarray: ...


class Volume3DFMEncoder(ModalityEncoder):
    """Wrap any callable volume -> embedding (e.g. a torch 3D ViT). Kept model-agnostic on purpose."""

    def __init__(self, name: str, modality: str, description_prefix: str, dim: int,
                 source: VolumeSource, embed: Callable[[np.ndarray], np.ndarray]):
        self.name, self.modality, self.prefix, self.dim = name, modality, description_prefix, dim
        self.src, self.embed = source, embed

    def available(self, case: PatientCase) -> bool:
        return any(i.modality == self.modality and (i.description or "").startswith(self.prefix)
                   for i in case.imaging)

    def _encode(self, case: PatientCase) -> np.ndarray:
        return self.embed(self.src.load(case, self.prefix))
