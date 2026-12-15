# onkorag\learning\environment.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\learning\environment.py](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/environment.py)
Source SHA-256: `248be98f716a027bf3f548d276e5e15201832a3a216e5b3eb0e65d1095f9dbd9`

## Module documentation

Trainable latent-distance and natural-language literature ranking weights.

## AgentEnvironment

Defined at [onkorag\learning\environment.py:10](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/environment.py:10).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 8. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.centroids`, `self.classes_`, `self.frozen`, `self.latent_weights`, `self.mean`, `self.noise_std`, `self.retrieval_weights`, `self.rng`, `self.scale`, `self.updates`.

### Method `__init__`

```python
def __init__(self, X, labels, seed=0)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `X = np.asarray(X, float)`
- Conditional branch: `X.ndim != 2 or len(X) != len(labels) or (not np.isfinite(X).all())`.
- `self.classes_ = sorted(set(labels))`
- Conditional branch: `len(self.classes_) < 2`.
- `self.mean = X.mean(0)`
- `self.scale = np.maximum(X.std(0), 0.1)`
- `z = (X - self.mean) / self.scale`
- `self.centroids = np.array([z[np.array(labels) == label].mean(0) for label in self.classes_])`
- `self.latent_weights = np.ones(X.shape[1])`
- `self.retrieval_weights = np.array([1.0, 0.5, 0.5])`
- `self.rng = np.random.default_rng(seed)`
- `self.noise_std = 0.0`
- `self.frozen = False`
- `self.updates = 0`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid patient latent matrix')
raise ValueError('Need at least two reference treatment combinations')
```


#### Collaborators and side effects

`ValueError`, `X.mean`, `X.std`, `len`, `np.array`, `np.asarray`, `np.isfinite`, `np.isfinite(X).all`, `np.maximum`, `np.ones`, `np.random.default_rng`, `set`, `sorted`, `z[np.array(labels) == label].mean`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `index`

```python
def index(self, labels)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return np.array([self.classes_.index(label) if label in self.classes_ else -1 for label in labels])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.array([self.classes_.index(label) if label in self.classes_ else -1 for label in labels])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.array`, `self.classes_.index`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `features`

```python
def features(self, X)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `z = (np.asarray(X, float) - self.mean) / self.scale`
- Conditional branch: `not np.isfinite(z).all()`.
- Conditional branch: `self.noise_std`.
- `return -(z[:, None, :] - self.centroids[None, :, :]) ** 2 / len(self.mean)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
-(z[:, None, :] - self.centroids[None, :, :]) ** 2 / len(self.mean)
```


Explicitly raised exceptions:

```python
raise ValueError('Non-finite patient vector')
```


#### Collaborators and side effects

`ValueError`, `len`, `np.asarray`, `np.isfinite`, `np.isfinite(z).all`, `self.rng.normal`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `predict_proba`

```python
def predict_proba(self, X)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `scores = self.features(X) @ self.latent_weights`
- `exp = np.exp(scores - scores.max(1, keepdims=True))`
- `return exp / exp.sum(1, keepdims=True)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
exp / exp.sum(1, keepdims=True)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`exp.sum`, `np.exp`, `scores.max`, `self.features`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `update`

```python
def update(self, x, label, metric, retrieved, cited, *, learning_rate=0.05, split='train')
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.frozen or split != 'train'`.
- Conditional branch: `not metric['close_enough']`.
- Conditional branch: `not np.isfinite(learning_rate) or learning_rate <= 0`.
- `reward = metric['composite']`
- `noise = self.noise_std`
- `self.noise_std = 0.0`
- Protected execution with handlers for .
- `logits = features @ self.latent_weights`
- `p = np.exp(logits - logits.max())`
- `p /= p.sum()`
- `gradient = features[self.classes_.index(label)] - p @ features`
- `self.latent_weights = np.clip(self.latent_weights + learning_rate * reward * gradient, 0.05, 20.0)`
- `chosen = [v for key, v in retrieved.items() if key in cited]`
- Conditional branch: `chosen and retrieved`.
- `self.updates += 1`
- `return True`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
False
True
```


Explicitly raised exceptions:

```python
raise ValueError('Only training episodes may update an unfrozen environment')
raise ValueError('Invalid learning rate')
```


#### Collaborators and side effects

`ValueError`, `list`, `logits.max`, `np.asarray`, `np.clip`, `np.exp`, `np.isfinite`, `np.mean`, `p.sum`, `retrieved.items`, `retrieved.values`, `self.classes_.index`, `self.features`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `freeze`

```python
def freeze(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.noise_std = 0.0`
- `self.frozen = True`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `state`

```python
def state(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return {key: getattr(self, key).tolist() for key in ('mean', 'scale', 'centroids', 'latent_weights', 'retrieval_weights')} | {'classes': self.classes_, 'updates': self.updates, 'frozen': self.frozen}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{key: getattr(self, key).tolist() for key in ('mean', 'scale', 'centroids', 'latent_weights', 'retrieval_weights')} | {'classes': self.classes_, 'updates': self.updates, 'frozen': self.frozen}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`getattr`, `getattr(self, key).tolist`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `restore`

```python
def restore(self, state)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `state['classes'] != self.classes_ or len(state['mean']) != len(self.mean)`.
- Iteration: `key` over `('mean', 'scale', 'centroids', 'latent_weights', 'retrieval_weights')`.
- Conditional branch: `(self.scale <= 0).any() or (self.latent_weights <= 0).any() or (self.retrieval_weights <= 0).any()`.
- `self.updates = state['updates']`
- `self.freeze()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Environment label/encoder dimensions changed')
raise ValueError('Invalid saved environment weights')
raise ValueError('Environment scales and weights must be positive')
```


#### Collaborators and side effects

`(self.latent_weights <= 0).any`, `(self.retrieval_weights <= 0).any`, `(self.scale <= 0).any`, `ValueError`, `getattr`, `len`, `np.asarray`, `np.isfinite`, `np.isfinite(value).all`, `self.freeze`, `setattr`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["AgentEnvironment"]
  C --> M0["__init__"]
  C --> M1["index"]
  C --> M2["features"]
  C --> M3["predict_proba"]
  M3 --> M2
  C --> M4["update"]
  M4 --> M2
  C --> M5["freeze"]
  C --> M6["state"]
  C --> M7["restore"]
  M7 --> M5
```

## EnvironmentRetriever

Defined at [onkorag\learning\environment.py:97](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/environment.py:97).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.last_features`, `self.retriever`.

### Method `__init__`

```python
def __init__(self, chunks, environment, k=4, embed=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.retriever = HybridRetriever(chunks, embed=embed)`
- `self.env, self.k, self.last_features = (environment, k, {})`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`HybridRetriever`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `__call__`

```python
def __call__(self, case)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `queries = automatic_queries(case)`
- `pool = {}`
- `context = {'entity': case.entity, 'histology': case.icdo3_morphology, 'stage': case.uicc_stage, 'biomarker': list(case.biomarkers.values())}`
- Iteration: `query` over `queries`.
- `peak = max(1e-12, max((s for _, s in pool.values()), default=1))`
- `disease = set(tok(DISEASES.get(case.entity, case.icd10 or 'cancer')))`
- `genes = {v.gene.lower() for v in case.variants}`
- `features = {}`
- Iteration: `(key, (chunk, score))` over `pool.items()`.
- `ordered = sorted(pool, key=lambda key: -float(features[key] @ self.env.retrieval_weights))[:self.k]`
- `self.last_features = features`
- `return (queries, [Evidence(key, pool[key][0].source, pool[key][0].text, pool[key][0].therapy_codes) for key in ordered])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(queries, [Evidence(key, pool[key][0].source, pool[key][0].text, pool[key][0].therapy_codes) for key in ordered])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`DISEASES.get`, `Evidence`, `automatic_queries`, `case.biomarkers.values`, `len`, `list`, `max`, `np.array`, `pool.get`, `pool.items`, `pool.values`, `self.retriever.search`, `set`, `sorted`, `tok`, `v.gene.lower`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["EnvironmentRetriever"]
  C --> M0["__init__"]
  C --> M1["__call__"]
```
