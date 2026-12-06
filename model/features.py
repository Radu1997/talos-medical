"""Tabular featurisation of oBDS / MTB / Pathologie fields + concatenation of modality encoders."""
from __future__ import annotations

import re

import numpy as np
from sklearn.feature_extraction import DictVectorizer, FeatureHasher

from onkorag.core.domain import PatientCase
from onkorag.encoders.base import ModalityEncoder

STAGE_ORD = {"0": 0, "I": 1, "II": 2, "III": 3, "IV": 4}
PRIOR = ("OP", "ST", "CH", "IM", "ZS", "HO")
POSITIVE = {"pos", "positive", "high", "msi-h", "amplified"}


def _stage(s: str | None) -> float:
    if not s:
        return np.nan
    m = re.match(r"(IV|III|II|I|0)", s.upper())
    return float(STAGE_ORD[m.group(1)]) if m else np.nan


def _tnm_num(x: str | None) -> float:
    if not x:
        return np.nan
    m = re.search(r"(\d)", x)
    return float(m.group(1)) if m else np.nan


class Featurizer:
    def __init__(self, encoders: list[ModalityEncoder] | None = None):
        self.encoders = encoders or []
        self.entities: list[str] = []
        self.biomarker_keys: list[str] = []
        self.structured_vectorizer = DictVectorizer(sparse=True, dtype=np.float32)
        self.structured_oov_hasher = FeatureHasher(n_features=512, input_type="dict",
                                                  alternate_sign=False, dtype=np.float32)
        self._structured_fitted = False

    def fit(self, cases: list[PatientCase]) -> "Featurizer":
        self.entities = sorted({c.entity for c in cases})
        self.biomarker_keys = sorted({k for c in cases for k in c.biomarkers})
        self.structured_vectorizer.fit([self._structured_features(c) for c in cases])
        self._structured_fitted = True
        for e in self.encoders:  # encoders with learned state (e.g. PCA) see TRAIN cases only
            if hasattr(e, "fit"):
                e.fit(cases)
        return self

    def tabular(self, c: PatientCase) -> np.ndarray:
        ent = [1.0 if c.entity == e else 0.0 for e in self.entities]
        raw = [_stage(c.uicc_stage), _tnm_num(c.t), _tnm_num(c.n), _tnm_num(c.m),
               _tnm_num(c.grading), (c.age_at_dx or np.nan) / 100.0]
        miss = [1.0 if np.isnan(v) else 0.0 for v in raw]
        vals = [0.0 if np.isnan(v) else v for v in raw]
        prior = [1.0 if p in c.prior_therapies else 0.0 for p in PRIOR]
        bm = [1.0 if str(c.biomarkers.get(k, "")).lower() in POSITIVE else 0.0 for k in self.biomarker_keys]
        numeric = np.asarray(ent + vals + miss + prior + bm, dtype=np.float32)
        return np.concatenate([numeric, self.structured(c)])

    def structured(self, c: PatientCase) -> np.ndarray:
        """Exact train vocabulary plus a hash fallback for unseen test-time fields/values."""
        if not self._structured_fitted:
            return np.zeros(0, dtype=np.float32)
        features = self._structured_features(c)
        vocabulary = self.structured_vectorizer.vocabulary_
        known = {key: value for key, value in features.items() if key in vocabulary}
        unknown = {key: value for key, value in features.items() if key not in vocabulary}
        exact = self.structured_vectorizer.transform([known]).toarray()[0]
        oov = self.structured_oov_hasher.transform([unknown]).toarray()[0]
        return np.concatenate([exact, oov])

    @staticmethod
    def _structured_features(c: PatientCase) -> dict[str, float]:
        from onkorag.encoders.clinical_text import patient_parameters
        params = patient_parameters(c)
        features: dict[str, float] = {}
        known = ("Condition.diagnosis", "Patient.histology", "Patient.stage", "Patient.T",
                 "Patient.N", "Patient.M", "Patient.grade", "Patient.age_at_diagnosis_years")
        for key in known:
            if key not in params:
                features["missing:" + key] = 1.0
        groups = {"genomic": ("Variant.", "Biomarker."), "proteomic": ("Protein.",),
                  "pathology": ("Pathology.", "FHIR.Observation.", "Observation."),
                  "imaging": ("Imaging.",), "history": ("History.",)}
        for name, prefixes in groups.items():
            if any(key.startswith(prefixes) for key in params):
                features["modality:" + name] = 1.0
        observation_codes = {}
        for key, value in params.items():
            match = re.match(r"FHIR\.Observation\.(\d+)\.code$", key)
            if match:
                observation_codes[match.group(1)] = re.sub(r"[^a-z0-9]+", "_", str(value).casefold()).strip("_")
        for key, value in params.items():
            match = re.match(r"FHIR\.Observation\.(\d+)\.(.+)$", key)
            canonical = ("FHIR.Observation." + observation_codes.get(match.group(1), "unknown") + "." + match.group(2)
                         if match else key)
            features["field:" + canonical] = 1.0
            text = str(value).strip().casefold()
            if not text:
                features["missing-value:" + canonical] = 1.0
                continue
            features["value:" + canonical + "=" + text] = 1.0
            for token in re.findall(r"[a-z0-9.+/-]+", text):
                if len(token) > 1:
                    features["token:" + canonical + ":" + token] = 1.0
            match = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*([a-z%/0-9.-]*)\s*", text)
            if match:
                number, unit = float(match.group(1)), match.group(2)
                bucket = f"{number:.5g}"
                features["numeric:" + canonical + ":" + unit + "=" + bucket] = float(np.sign(number) * np.log1p(abs(number)))
        return features

    def transform(self, cases: list[PatientCase]) -> np.ndarray:
        rows = []
        for c in cases:
            parts = [self.tabular(c)] + [e.encode(c) for e in self.encoders]
            rows.append(np.concatenate(parts))
        return np.vstack(rows)
