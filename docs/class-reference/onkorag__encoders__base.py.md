# onkorag\encoders\base.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\encoders\base.py](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/base.py)
Source SHA-256: `6e0608d3b78e045abb195aaaee2181d80ca1c4d947ba809abfdfb724ea68ece8`

## Module documentation

Define the common modality encoder interface.

## ModalityEncoder

Defined at [onkorag\encoders\base.py:11](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/base.py:11).

### Class documentation

Maps one modality of a case to a fixed-length vector. Missing modality -> zeros + mask bit.

Inheritance: `ABC`.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name: str
dim: int
```


Instance attributes assigned directly in this class: none detected.

### Method `available`

```python
def available(self, case: PatientCase) -> bool
```

Decorators: `abstractmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `...`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_encode`

```python
def _encode(self, case: PatientCase) -> np.ndarray
```

Decorators: `abstractmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `...`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `encode`

```python
def encode(self, case: PatientCase) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not self.available(case)`.
- `v = np.asarray(self._encode(case), dtype=float).ravel()`
- `assert v.shape == (self.dim,), f'{self.name}: expected {self.dim}, got {v.shape}'`
- `return np.concatenate([v, [1.0]])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.zeros(self.dim + 1)
np.concatenate([v, [1.0]])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.asarray`, `np.asarray(self._encode(case), dtype=float).ravel`, `np.concatenate`, `np.zeros`, `self._encode`, `self.available`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ModalityEncoder"]
  C --> M0["available"]
  C --> M1["_encode"]
  C --> M2["encode"]
  M2 --> M1
  M2 --> M0
```
