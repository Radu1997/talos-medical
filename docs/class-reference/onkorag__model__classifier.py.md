# onkorag\model\classifier.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\model\classifier.py](C:/Users/radur/Desktop/onkorag/src/onkorag/model/classifier.py)
Source SHA-256: `3e647bd47e5ff7b8b82b3a28d824a181cfeb83cbd7aa90ea19f06ead7ff6240b`

## Module documentation

Tree-ensemble proxy classifier for observed treatment combinations.

This model is a candidate-label helper for split conformal prediction; it does not train,
update, or stand in for the care-plan language model, and predicts received-treatment labels
rather than treatment benefit or clinical appropriateness.

## TreatmentClassifier

Defined at [onkorag\model\classifier.py:13](C:/Users/radur/Desktop/onkorag/src/onkorag/model/classifier.py:13).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.classes_`, `self.model`.

### Method `__init__`

```python
def __init__(self, n_estimators: int=300, random_state: int=0)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.model = ExtraTreesClassifier(n_estimators=n_estimators, min_samples_leaf=1, class_weight=None, random_state=random_state, n_jobs=-1)`
- `self.classes_: list[str] = []`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`ExtraTreesClassifier`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fit`

```python
def fit(self, X: np.ndarray, labels: list[str]) -> 'TreatmentClassifier'
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.model.fit(X, labels)`
- `self.classes_ = list(self.model.classes_)`
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`list`, `self.model.fit`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `predict_proba`

```python
def predict_proba(self, X: np.ndarray) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.model.predict_proba(X)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.model.predict_proba(X)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.model.predict_proba`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `index`

```python
def index(self, labels: list[str]) -> np.ndarray
```

Decorators: none.

Label -> column index; unseen labels map to -1 (always miscovered: honest accounting).

#### Implementation behavior

- `lut = {c: i for i, c in enumerate(self.classes_)}`
- `return np.array([lut.get(l, -1) for l in labels])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.array([lut.get(l, -1) for l in labels])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`enumerate`, `lut.get`, `np.array`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["TreatmentClassifier"]
  C --> M0["__init__"]
  C --> M1["fit"]
  C --> M2["predict_proba"]
  C --> M3["index"]
```
