"""Clinical-text foundation-model features. Never substitutes for image/protein encoders."""
import numpy as np

from onkorag.encoders.base import ModalityEncoder
from onkorag.core.config import HuggingFaceCfg
from onkorag.integrations.http import post_json, ProviderError
from onkorag.encoders.clinical_text import patient_embedding_chunks


class HuggingFaceTextEncoder(ModalityEncoder):
    name = "hf_clinical_text"

    def __init__(self, cfg: HuggingFaceCfg, egress):
        if not cfg.token():
            raise ValueError("Set [huggingface].api_token or HF_TOKEN")
        if cfg.dimensions < 1:
            raise ValueError("Embedding dimensions must be positive")
        self.cfg, self.dim, self.egress = cfg, cfg.dimensions, egress
        self.url = cfg.endpoint or (
            f"https://router.huggingface.co/hf-inference/models/{cfg.model}/pipeline/feature-extraction")
        egress.check(self.url)
        self._cache = {}

    def available(self, case):
        return case.icd10 is not None

    def _encode(self, case):
        # Neither identity, source provenance nor supervision labels leave the process.
        vectors = np.stack([self.encode_text(text) for text in patient_embedding_chunks(case)])
        vector = vectors.mean(axis=0)
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector

    def encode_text(self, text):
        """Embed a corpus/query string with the exact configured clinical text model."""
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Embedding text must be nonempty")
        if text not in self._cache:
            data = post_json(self.url, {"inputs": text, "normalize": True, "truncate": True},
                             self.cfg.token(), self.cfg.timeout, self.egress)
            try:
                vector = np.asarray(data, dtype=float)
                if vector.shape == (1, self.dim):
                    vector = vector[0]
                if vector.shape != (self.dim,) or not np.isfinite(vector).all():
                    raise ValueError()
            except (TypeError, ValueError):
                raise ProviderError(f"Expected one finite pooled embedding of dimension {self.dim}") from None
            self._cache[text] = vector
        return self._cache[text].copy()
