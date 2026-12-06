"""Trainable latent-distance and natural-language literature ranking weights."""

import numpy as np

from onkorag.agent.tools import Evidence
from onkorag.rag.pubmed import automatic_queries, DISEASES
from onkorag.rag.retriever import HybridRetriever, tok


class AgentEnvironment:
    def __init__(self, X, labels, seed=0):
        X = np.asarray(X, float)
        if X.ndim != 2 or len(X) != len(labels) or not np.isfinite(X).all():
            raise ValueError('Invalid patient latent matrix')
        self.classes_ = sorted(set(labels))
        if len(self.classes_) < 2:
            raise ValueError('Need at least two reference treatment combinations')
        self.mean = X.mean(0)
        self.scale = np.maximum(X.std(0), 0.1)
        z = (X - self.mean) / self.scale
        self.centroids = np.array([z[np.array(labels) == label].mean(0) for label in self.classes_])
        self.latent_weights = np.ones(X.shape[1])
        self.retrieval_weights = np.array([1.0, 0.5, 0.5])
        self.rng = np.random.default_rng(seed)
        self.noise_std = 0.0
        self.frozen = False
        self.updates = 0

    def index(self, labels):
        return np.array([self.classes_.index(label) if label in self.classes_ else -1 for label in labels])

    def features(self, X):
        z = (np.asarray(X, float) - self.mean) / self.scale
        if not np.isfinite(z).all():
            raise ValueError('Non-finite patient vector')
        if self.noise_std:
            z = z + self.rng.normal(0, self.noise_std, z.shape)
        return -((z[:, None, :] - self.centroids[None, :, :]) ** 2) / len(self.mean)

    def predict_proba(self, X):
        scores = self.features(X) @ self.latent_weights
        exp = np.exp(scores - scores.max(1, keepdims=True))
        return exp / exp.sum(1, keepdims=True)

    def update(self, x, label, metric, retrieved, cited, *, learning_rate=0.05, split='train'):
        if self.frozen or split != 'train':
            raise ValueError('Only training episodes may update an unfrozen environment')
        if not metric['close_enough']:
            return False
        if not np.isfinite(learning_rate) or learning_rate <= 0:
            raise ValueError('Invalid learning rate')
        reward = metric['composite']
        noise = self.noise_std
        self.noise_std = 0.0
        try:
            features = self.features(np.asarray(x)[None])[0]
        finally:
            self.noise_std = noise
        logits = features @ self.latent_weights
        p = np.exp(logits - logits.max())
        p /= p.sum()
        gradient = features[self.classes_.index(label)] - p @ features
        self.latent_weights = np.clip(self.latent_weights + learning_rate * reward * gradient, 0.05, 20.0)
        chosen = [v for key, v in retrieved.items() if key in cited]
        if chosen and retrieved:
            gradient = np.mean(chosen, axis=0) - np.mean(list(retrieved.values()), axis=0)
            self.retrieval_weights = np.clip(
                self.retrieval_weights + learning_rate * reward * gradient, 0.05, 20.0
            )
        self.updates += 1
        return True

    def freeze(self):
        self.noise_std = 0.0
        self.frozen = True

    def state(self):
        return {
            key: getattr(self, key).tolist()
            for key in ('mean', 'scale', 'centroids', 'latent_weights', 'retrieval_weights')
        } | {'classes': self.classes_, 'updates': self.updates, 'frozen': self.frozen}

    def restore(self, state):
        if state['classes'] != self.classes_ or len(state['mean']) != len(self.mean):
            raise ValueError('Environment label/encoder dimensions changed')
        for key in ('mean', 'scale', 'centroids', 'latent_weights', 'retrieval_weights'):
            value = np.asarray(state[key], float)
            if value.shape != getattr(self, key).shape or not np.isfinite(value).all():
                raise ValueError('Invalid saved environment weights')
            setattr(self, key, value)
        if (self.scale <= 0).any() or (self.latent_weights <= 0).any() or (self.retrieval_weights <= 0).any():
            raise ValueError('Environment scales and weights must be positive')
        self.updates = state['updates']
        self.freeze()


class EnvironmentRetriever:
    def __init__(self, chunks, environment, k=4, embed=None):
        self.retriever = HybridRetriever(chunks, embed=embed)
        self.env, self.k, self.last_features = environment, k, {}

    def __call__(self, case):
        queries = automatic_queries(case)
        pool = {}
        context = {
            "entity": case.entity,
            "histology": case.icdo3_morphology,
            "stage": case.uicc_stage,
            "biomarker": list(case.biomarkers.values()),
        }
        for query in queries:
            for chunk, score in self.retriever.search(query, k=self.k * 4, context=context):
                pool[chunk.id] = (chunk, max(score, pool.get(chunk.id, (None, 0))[1]))
        peak = max(1e-12, max((s for _, s in pool.values()), default=1))
        disease = set(tok(DISEASES.get(case.entity, case.icd10 or 'cancer')))
        genes = {v.gene.lower() for v in case.variants}
        features = {}
        for key, (chunk, score) in pool.items():
            words = set(tok(chunk.text))
            features[key] = np.array(
                [
                    score / peak,
                    len(words & disease) / max(len(disease), 1),
                    len(words & genes) / max(len(genes), 1),
                ]
            )
        ordered = sorted(pool, key=lambda key: -float(features[key] @ self.env.retrieval_weights))[: self.k]
        self.last_features = features
        return queries, [
            Evidence(key, pool[key][0].source, pool[key][0].text, pool[key][0].therapy_codes)
            for key in ordered
        ]
