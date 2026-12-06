"""Slide embeddings precomputed by a pathology foundation model (e.g. TITAN on TCGA).

No GPU needed. TITAN was not pretrained on TCGA, so using it on TCGA does not leak test data
into pretraining. Weights/features are gated (non-commercial, institutional HF account).

Embeddings are high-dimensional (TITAN: 768) relative to the number of cases per label, so they
are reduced with PCA fitted on TRAIN cases only (fit() is called by Featurizer.fit).
"""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA

from onkorag.core.domain import PatientCase
from onkorag.encoders.base import ModalityEncoder


def _patient_id(slide_name: str) -> str:
    """'TCGA-AA-3511-01Z-00-DX1.<uuid>.svs' -> 'TCGA-AA-3511'."""
    return "-".join(Path(str(slide_name)).name.split("-")[:3]).split(".")[0]


def load_slide_embeddings(path: str | Path) -> dict[str, np.ndarray]:
    """Accepts {slide: vec}, {'embeddings': array, 'filenames'|'slide_ids': list}, or a DataFrame.
    Returns {patient_barcode: mean embedding over that patient's slides}."""
    with open(path, "rb") as f:
        obj = pickle.load(f)
    pairs: list[tuple[str, np.ndarray]] = []
    if hasattr(obj, "iterrows"):  # pandas DataFrame
        obj = {str(i): np.asarray(r, float) for i, r in obj.iterrows()}
    if isinstance(obj, dict):
        emb_key = next((k for k in ("embeddings", "features", "embeds") if k in obj), None)
        id_key = next((k for k in ("filenames", "slide_ids", "slides", "ids") if k in obj), None)
        if emb_key and id_key:
            pairs = list(zip(obj[id_key], np.asarray(obj[emb_key], float)))
        else:
            pairs = [(k, np.asarray(v, float).ravel()) for k, v in obj.items()]
    if not pairs:
        raise ValueError(f"unrecognised embedding file layout: {type(obj)}")
    by_patient: dict[str, list[np.ndarray]] = {}
    for name, vec in pairs:
        by_patient.setdefault(_patient_id(name), []).append(np.asarray(vec, float).ravel())
    return {p: np.mean(v, 0) for p, v in by_patient.items()}


class PrecomputedSlideEncoder(ModalityEncoder):
    def __init__(self, embeddings: dict[str, np.ndarray], n_components: int = 32,
                 name: str = "pathology_fm"):
        self.emb, self.dim, self.name = embeddings, n_components, name
        self.pca: PCA | None = None

    def fit(self, cases: list[PatientCase]) -> "PrecomputedSlideEncoder":
        X = np.stack([self.emb[c.pseudonym] for c in cases if c.pseudonym in self.emb])
        self.dim = min(self.dim, X.shape[0], X.shape[1])
        self.pca = PCA(n_components=self.dim, random_state=0).fit(X)
        return self

    def available(self, case: PatientCase) -> bool:
        return case.pseudonym in self.emb

    def _encode(self, case: PatientCase) -> np.ndarray:
        assert self.pca is not None, "call fit() on training cases first"
        return self.pca.transform(self.emb[case.pseudonym][None, :])[0]
