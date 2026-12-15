# onkorag\conformal\claims.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\conformal\claims.py](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/claims.py)
Source SHA-256: `6b649f9d8fc719e95ca65668e6d509248e4b668cf22f98eb67659c5fca9ca321`

## Module documentation

Conformal factuality filter for generated rationale claims (Mohri & Hashimoto, ICML 2024).

Calibration example i: claims with support scores s_ij and labels a_ij (1 = supported by the cited
source, judged by a clinician annotator). Define r_i = max_{j: a_ij = 0} s_ij (or -inf).
tau = conformal quantile of {r_i}. At test time keep claims with s > tau. Then
    P( every retained claim is supported ) >= 1 - alpha.
'Supported' = entailed by the cited guideline/evidence chunk; it is NOT 'clinically correct'.

## ConformalClaimFilter

Defined at [onkorag\conformal\claims.py:18](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/claims.py:18).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.alpha`, `self.n_calibration`, `self.tau`.

### Method `__init__`

```python
def __init__(self, alpha: float=0.1)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not 0 < alpha < 1`.
- `self.alpha = alpha`
- `self.tau = math.inf`
- `self.n_calibration = 0`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Claim alpha must be strictly between 0 and 1')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `calibrate`

```python
def calibrate(self, examples: list[tuple[np.ndarray, np.ndarray]]) -> 'ConformalClaimFilter'
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `r = []`
- Iteration: `(scores, supported)` over `examples`.
- `self.tau = conformal_quantile(np.array(r), self.alpha)`
- `self.n_calibration = len(examples)`
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

```python
raise ValueError('Claim calibration requires finite scores and explicit boolean labels of matching shape')
```


#### Collaborators and side effects

`ValueError`, `bad.max`, `conformal_quantile`, `len`, `np.array`, `np.asarray`, `np.isfinite`, `np.isfinite(scores).all`, `r.append`, `supported.astype`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `keep`

```python
def keep(self, scores: np.ndarray) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return np.asarray(scores, float) > self.tau`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.asarray(scores, float) > self.tau
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.asarray`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ConformalClaimFilter"]
  C --> M0["__init__"]
  C --> M1["calibrate"]
  C --> M2["keep"]
```
