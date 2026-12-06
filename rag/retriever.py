"""BM25 with metadata pre-filtering (entity, therapy code). Dense / hybrid retrieval can be
plugged in behind the same interface (e.g. a locally hosted multilingual embedding model)."""
from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

from onkorag.rag.corpus import Chunk

TOKEN = re.compile(r"[a-zA-Z0-9äöüÄÖÜß\-\+]+")


def tok(s: str) -> list[str]:
    return [t.lower() for t in TOKEN.findall(s)]


class BM25Retriever:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.docs = [tok(c.text + " " + c.source) for c in chunks]
        self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)
        df = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.tf = [Counter(d) for d in self.docs]

    def _score(self, q: list[str], i: int) -> float:
        dl, tf, s = len(self.docs[i]), self.tf[i], 0.0
        for t in q:
            if t in tf:
                f = tf[t]
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s

    def search(self, query: str, k: int = 5, entity: str | None = None,
               therapy_code: str | None = None, context: dict | None = None) -> list[tuple[Chunk, float]]:
        q = tok(query)
        cand = []
        for i, c in enumerate(self.chunks):
            if context and not HybridRetriever._compatible(c, context):
                continue
            if entity and c.entity not in ("*", entity):
                continue
            if therapy_code and c.therapy_codes and therapy_code not in c.therapy_codes:
                continue
            cand.append((c, self._score(q, i)))
        cand.sort(key=lambda x: -x[1])
        return [x for x in cand[:k] if x[1] > 0]


class HybridRetriever:
    """Metadata-filtered BM25+dense retrieval with an explicit, testable embedder hook.

    `embed(texts)` must return one finite vector per text. Dense retrieval is optional;
    without it this class retains BM25 behavior. Context filters are conservative:
    missing evidence metadata is allowed, but a known conflicting value is excluded.
    """
    def __init__(self, chunks: list[Chunk], embed=None, *, lexical_weight: float = .5,
                 dense_weight: float = .5):
        if lexical_weight < 0 or dense_weight < 0 or lexical_weight + dense_weight <= 0:
            raise ValueError("Hybrid retrieval weights must be nonnegative and nonzero")
        self.chunks = chunks
        self.lexical = BM25Retriever(chunks)
        self._index_by_id = {c.id: i for i,c in enumerate(chunks)}
        self.embed = embed
        self.lexical_weight = lexical_weight
        self.dense_weight = dense_weight if embed is not None else 0.0
        self._vectors = None
        if embed is not None:
            self._vectors = self._normalize(embed([c.text for c in chunks]), len(chunks))

    @staticmethod
    def _normalize(value, count):
        matrix = np.asarray(value, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != count or not np.isfinite(matrix).all():
            raise ValueError("Embedder must return a finite 2D vector per text")
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        return matrix / np.maximum(norms, 1e-12)

    @staticmethod
    def _compatible(chunk, context):
        if not context:
            return True
        if context.get("entity") and chunk.entity not in ("*", context["entity"]):
            return False
        checks = (("histology", chunk.histology), ("stage", chunk.stages),
                  ("biomarker", chunk.biomarkers))
        for key, known in checks:
            requested = context.get(key)
            requested = (requested if isinstance(requested, (list, tuple, set)) else
                         requested.split(",") if isinstance(requested, str) and "," in requested else [requested])
            if any(requested) and known and not any(str(x).casefold() == str(y).casefold()
                                                     for x in requested if x for y in known):
                return False
        allowed_types = context.get("source_types")
        if allowed_types and chunk.source_type not in allowed_types:
            return False
        not_after = context.get("not_after")
        if not_after and chunk.publication_date and chunk.publication_date > not_after:
            return False
        return True

    def search(self, query: str, k: int = 5, *, context: dict | None = None,
               entity: str | None = None, therapy_code: str | None = None):
        context = dict(context or {})
        if entity:
            context.setdefault("entity", entity)
        eligible = [i for i, c in enumerate(self.chunks) if self._compatible(c, context)
                    and (not therapy_code or not c.therapy_codes or therapy_code in c.therapy_codes)]
        if not eligible or k < 1:
            return []
        lexical = dict((self._index_by_id[c.id], score) for c, score in
                       self.lexical.search(query, k=len(self.chunks), entity=entity, therapy_code=therapy_code))
        peak = max(lexical.values(), default=0.)
        lex = np.asarray([lexical.get(i, 0.) / max(peak, 1e-12) for i in eligible])
        dense = np.zeros(len(eligible), dtype=float)
        if self.embed is not None:
            q = self._normalize(self.embed([query]), 1)[0]
            dense = np.asarray(self._vectors[eligible] @ q, dtype=float)
            dense = np.clip((dense + 1.) / 2., 0., 1.)
        denom = self.lexical_weight + self.dense_weight
        scores = (self.lexical_weight * lex + self.dense_weight * dense) / denom
        order = np.argsort(scores)[::-1][:k]
        return [(self.chunks[eligible[i]], float(scores[i])) for i in order if scores[i] > 0]


def retrieval_metrics(ranked_ids, relevant_ids, k_values=(1, 3, 5, 10)):
    """Recall@k, reciprocal rank and nDCG@k for retrieval-only evaluation."""
    relevant = set(relevant_ids)
    ranking = list(ranked_ids)
    if not relevant:
        return {f"recall@{k}": None for k in k_values} | {"mrr": None} | {f"ndcg@{k}": None for k in k_values}
    first = next((i for i, item in enumerate(ranking, 1) if item in relevant), None)
    out = {"mrr": 1 / first if first else 0.0}
    for k in k_values:
        hits = [1 for item in ranking[:k] if item in relevant]
        out[f"recall@{k}"] = len(set(ranking[:k]) & relevant) / len(relevant)
        dcg = sum(1 / math.log2(rank + 1) for rank, item in enumerate(ranking[:k], 1) if item in relevant)
        ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(k, len(relevant)) + 1))
        out[f"ndcg@{k}"] = dcg / ideal if ideal else 0.0
    return out
