# onkorag\model\features.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\model\features.py](C:/Users/radur/Desktop/onkorag/src/onkorag/model/features.py)
Source SHA-256: `194fccf0ab262e12e937a6e5f6643c53942a9b87535cc644ba0987c047b2d64e`

## Module documentation

Tabular featurisation of oBDS / MTB / Pathologie fields + concatenation of modality encoders.

## Featurizer

Defined at [onkorag\model\features.py:31](C:/Users/radur/Desktop/onkorag/src/onkorag/model/features.py:31).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 6. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._structured_fitted`, `self.biomarker_keys`, `self.encoders`, `self.entities`, `self.structured_oov_hasher`, `self.structured_vectorizer`.

### Method `__init__`

```python
def __init__(self, encoders: list[ModalityEncoder] | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.encoders = encoders or []`
- `self.entities: list[str] = []`
- `self.biomarker_keys: list[str] = []`
- `self.structured_vectorizer = DictVectorizer(sparse=True, dtype=np.float32)`
- `self.structured_oov_hasher = FeatureHasher(n_features=512, input_type='dict', alternate_sign=False, dtype=np.float32)`
- `self._structured_fitted = False`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`DictVectorizer`, `FeatureHasher`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fit`

```python
def fit(self, cases: list[PatientCase]) -> 'Featurizer'
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.entities = sorted({c.entity for c in cases})`
- `self.biomarker_keys = sorted({k for c in cases for k in c.biomarkers})`
- `self.structured_vectorizer.fit([self._structured_features(c) for c in cases])`
- `self._structured_fitted = True`
- Iteration: `e` over `self.encoders`.
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`e.fit`, `hasattr`, `self._structured_features`, `self.structured_vectorizer.fit`, `sorted`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `tabular`

```python
def tabular(self, c: PatientCase) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `ent = [1.0 if c.entity == e else 0.0 for e in self.entities]`
- `raw = [_stage(c.uicc_stage), _tnm_num(c.t), _tnm_num(c.n), _tnm_num(c.m), _tnm_num(c.grading), (c.age_at_dx or np.nan) / 100.0]`
- `miss = [1.0 if np.isnan(v) else 0.0 for v in raw]`
- `vals = [0.0 if np.isnan(v) else v for v in raw]`
- `prior = [1.0 if p in c.prior_therapies else 0.0 for p in PRIOR]`
- `bm = [1.0 if str(c.biomarkers.get(k, '')).lower() in POSITIVE else 0.0 for k in self.biomarker_keys]`
- `numeric = np.asarray(ent + vals + miss + prior + bm, dtype=np.float32)`
- `return np.concatenate([numeric, self.structured(c)])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.concatenate([numeric, self.structured(c)])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_stage`, `_tnm_num`, `c.biomarkers.get`, `np.asarray`, `np.concatenate`, `np.isnan`, `self.structured`, `str`, `str(c.biomarkers.get(k, '')).lower`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `structured`

```python
def structured(self, c: PatientCase) -> np.ndarray
```

Decorators: none.

Exact train vocabulary plus a hash fallback for unseen test-time fields/values.

#### Implementation behavior

- Conditional branch: `not self._structured_fitted`.
- `features = self._structured_features(c)`
- `vocabulary = self.structured_vectorizer.vocabulary_`
- `known = {key: value for key, value in features.items() if key in vocabulary}`
- `unknown = {key: value for key, value in features.items() if key not in vocabulary}`
- `exact = self.structured_vectorizer.transform([known]).toarray()[0]`
- `oov = self.structured_oov_hasher.transform([unknown]).toarray()[0]`
- `return np.concatenate([exact, oov])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.zeros(0, dtype=np.float32)
np.concatenate([exact, oov])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`features.items`, `np.concatenate`, `np.zeros`, `self._structured_features`, `self.structured_oov_hasher.transform`, `self.structured_oov_hasher.transform([unknown]).toarray`, `self.structured_vectorizer.transform`, `self.structured_vectorizer.transform([known]).toarray`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_structured_features`

```python
def _structured_features(c: PatientCase) -> dict[str, float]
```

Decorators: `staticmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from onkorag.encoders.clinical_text import patient_parameters`
- `params = patient_parameters(c)`
- `features: dict[str, float] = {}`
- `known = ('Condition.diagnosis', 'Patient.histology', 'Patient.stage', 'Patient.T', 'Patient.N', 'Patient.M', 'Patient.grade', 'Patient.age_at_diagnosis_years')`
- Iteration: `key` over `known`.
- `groups = {'genomic': ('Variant.', 'Biomarker.'), 'proteomic': ('Protein.',), 'pathology': ('Pathology.', 'FHIR.Observation.', 'Observation.'), 'imaging': ('Imaging.',), 'history': ('History.',)}`
- Iteration: `(name, prefixes)` over `groups.items()`.
- `observation_codes = {}`
- Iteration: `(key, value)` over `params.items()`.
- Iteration: `(key, value)` over `params.items()`.
- `return features`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
features
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`abs`, `any`, `float`, `groups.items`, `key.startswith`, `len`, `match.group`, `np.log1p`, `np.sign`, `observation_codes.get`, `params.items`, `patient_parameters`, `re.findall`, `re.fullmatch`, `re.match`, `re.sub`, `re.sub('[^a-z0-9]+', '_', str(value).casefold()).strip`, `str`, `str(value).casefold`, `str(value).strip`, `str(value).strip().casefold`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `transform`

```python
def transform(self, cases: list[PatientCase]) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `rows = []`
- Iteration: `c` over `cases`.
- `return np.vstack(rows)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.vstack(rows)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`e.encode`, `np.concatenate`, `np.vstack`, `rows.append`, `self.tabular`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Featurizer"]
  C --> M0["__init__"]
  C --> M1["fit"]
  M1 --> M4
  C --> M2["tabular"]
  M2 --> M3
  C --> M3["structured"]
  M3 --> M4
  C --> M4["_structured_features"]
  C --> M5["transform"]
  M5 --> M2
```
