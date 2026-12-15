# onkorag\conformal\split.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\conformal\split.py](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/split.py)
Source SHA-256: `ecec056518d0de8fa8d5591ebef07b413cb1b726d28108be4e74c7af84e49bfc`

## Module documentation

Split conformal prediction sets over treatment labels.

Guarantee (exchangeable calibration and test cases):
    P( Y_{n+1} \in C(X_{n+1}) ) >= 1 - alpha            (marginal)
With Mondrian groups g (e.g. tumour entity) and n_g >= min_n:
    P( Y \in C(X) | G = g ) >= 1 - alpha                 (group-conditional)
Y is the *tumour-board recommendation*, so coverage means "the board's choice is in the set",
not "the set contains the best treatment".

## SplitConformal

Defined at [onkorag\conformal\split.py:38](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/split.py:38).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.group_counts`, `self.n_calibration`, `self.n_unseen_labels`, `self.q_global`, `self.q_group`, `self.rng`.

### Method `__init__`

```python
def __init__(self, alpha: float=0.1, score: str='aps', min_group_n: int=30, seed: int=0)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `assert score in ('aps', 'lac')`
- `self.alpha, self.score, self.min_n = (alpha, score, min_group_n)`
- `self.rng = np.random.default_rng(seed)`
- `self.q_global = math.inf`
- `self.q_group: dict[str, float] = {}`
- `self.n_calibration = 0`
- `self.n_unseen_labels = 0`
- `self.group_counts: dict[str, int] = {}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.random.default_rng`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_all_scores`

```python
def _all_scores(self, probs: np.ndarray) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.score == 'lac'`.
- `return aps_scores(probs, self.rng.uniform(size=len(probs)))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
lac_scores(probs)
aps_scores(probs, self.rng.uniform(size=len(probs)))
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`aps_scores`, `lac_scores`, `len`, `self.rng.uniform`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `calibrate`

```python
def calibrate(self, probs: np.ndarray, y_idx: np.ndarray, groups: list[str] | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.n_calibration = len(y_idx)`
- `self.n_unseen_labels = int(np.sum(np.asarray(y_idx) < 0))`
- `self.group_counts = {}`
- `S = self._all_scores(probs)`
- `s = np.where(y_idx >= 0, S[np.arange(len(S)), np.clip(y_idx, 0, None)], np.inf)`
- `self.q_global = conformal_quantile(s, self.alpha)`
- `self.q_group = {}`
- Conditional branch: `groups is not None`.
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`conformal_quantile`, `int`, `len`, `np.arange`, `np.asarray`, `np.clip`, `np.sum`, `np.unique`, `np.where`, `self._all_scores`, `str`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `threshold`

```python
def threshold(self, group: str | None) -> tuple[float, bool]
```

Decorators: none.

Returns (q, group_conditional_guarantee_holds).

#### Implementation behavior

- Conditional branch: `group is not None and group in self.q_group`.
- `return (self.q_global, False)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(self.q_group[group], True)
(self.q_global, False)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `predict_sets`

```python
def predict_sets(self, probs: np.ndarray, groups: list[str] | None=None) -> list[np.ndarray]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `S = self._all_scores(probs)`
- `out = []`
- Iteration: `i` over `range(len(S))`.
- `return out`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
out
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`, `np.flatnonzero`, `out.append`, `range`, `self._all_scores`, `self.threshold`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["SplitConformal"]
  C --> M0["__init__"]
  C --> M1["_all_scores"]
  C --> M2["calibrate"]
  M2 --> M1
  C --> M3["threshold"]
  C --> M4["predict_sets"]
  M4 --> M1
  M4 --> M3
```
