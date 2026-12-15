# onkorag\encoders\precomputed.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\encoders\precomputed.py](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/precomputed.py)
Source SHA-256: `f766d53a31d5ad4a406f5e850e979e88f1f79320e45394c0adc20861e7c31ba7`

## Module documentation

Slide embeddings precomputed by a pathology foundation model (e.g. TITAN on TCGA).

No GPU needed. TITAN was not pretrained on TCGA, so using it on TCGA does not leak test data
into pretraining. Weights/features are gated (non-commercial, institutional HF account).

Embeddings are high-dimensional (TITAN: 768) relative to the number of cases per label, so they
are reduced with PCA fitted on TRAIN cases only (fit() is called by Featurizer.fit).

## PrecomputedSlideEncoder

Defined at [onkorag\encoders\precomputed.py:49](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/precomputed.py:49).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `ModalityEncoder`.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.dim`, `self.pca`.

### Method `__init__`

```python
def __init__(self, embeddings: dict[str, np.ndarray], n_components: int=32, name: str='pathology_fm')
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.emb, self.dim, self.name = (embeddings, n_components, name)`
- `self.pca: PCA | None = None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fit`

```python
def fit(self, cases: list[PatientCase]) -> 'PrecomputedSlideEncoder'
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `X = np.stack([self.emb[c.pseudonym] for c in cases if c.pseudonym in self.emb])`
- `self.dim = min(self.dim, X.shape[0], X.shape[1])`
- `self.pca = PCA(n_components=self.dim, random_state=0).fit(X)`
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`PCA`, `PCA(n_components=self.dim, random_state=0).fit`, `min`, `np.stack`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `available`

```python
def available(self, case: PatientCase) -> bool
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return case.pseudonym in self.emb`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
case.pseudonym in self.emb
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_encode`

```python
def _encode(self, case: PatientCase) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `assert self.pca is not None, 'call fit() on training cases first'`
- `return self.pca.transform(self.emb[case.pseudonym][None, :])[0]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.pca.transform(self.emb[case.pseudonym][None, :])[0]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.pca.transform`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PrecomputedSlideEncoder"]
  C --> M0["__init__"]
  C --> M1["fit"]
  C --> M2["available"]
  C --> M3["_encode"]
```
