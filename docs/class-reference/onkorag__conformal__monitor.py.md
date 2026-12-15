# onkorag\conformal\monitor.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\conformal\monitor.py](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/monitor.py)
Source SHA-256: `a9b9d3575edbc7e3bb7220809ec6bbd37fa771623c839af992d247bb9c7b4fba`

## Module documentation

Anytime-valid deployment monitor for coverage (testing by betting).

H0: for every t, E[Z_t | F_{t-1}] <= alpha_0, with Z_t = 1{board label not in set}.
Wealth for bet lambda in [0, 1/alpha_0):  W_t(l) = prod_s (1 + l (Z_s - alpha_0)) is a
nonnegative supermartingale under H0; a uniform mixture over a lambda grid is too.
Ville: P_H0( sup_t E_t >= 1/delta ) <= delta  -> raise an alarm, re-calibrate, review.

Note: conditional on a fixed calibration set the realised miscoverage is Beta-distributed around
alpha, so choose alpha_0 slightly above alpha (e.g. alpha + 0.03) to avoid alarms caused purely by
calibration-set luck.

## CoverageEProcess

Defined at [onkorag\conformal\monitor.py:17](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/monitor.py:17).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.lams`, `self.logw`, `self.t`.

### Method `__init__`

```python
def __init__(self, alpha0: float, delta: float=0.01, lambdas: np.ndarray | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.a0, self.delta = (alpha0, delta)`
- `self.lams = lambdas if lambdas is not None else np.linspace(0.05, 0.95, 10) / alpha0 * 0.5`
- `assert np.all(self.lams < 1 / alpha0)`
- `self.logw = np.zeros_like(self.lams, dtype=float)`
- `self.t = 0`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.all`, `np.linspace`, `np.zeros_like`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `update`

```python
def update(self, miscovered: bool) -> float
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `z = 1.0 if miscovered else 0.0`
- `self.logw += np.log1p(self.lams * (z - self.a0))`
- `self.t += 1`
- `return self.e_value`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.e_value
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.log1p`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `e_value`

```python
def e_value(self) -> float
```

Decorators: `property`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `m = self.logw.max()`
- `return float(np.exp(m) * np.mean(np.exp(self.logw - m)))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
float(np.exp(m) * np.mean(np.exp(self.logw - m)))
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`float`, `np.exp`, `np.mean`, `self.logw.max`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `alarm`

```python
def alarm(self) -> bool
```

Decorators: `property`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.e_value >= 1 / self.delta`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.e_value >= 1 / self.delta
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CoverageEProcess"]
  C --> M0["__init__"]
  C --> M1["update"]
  C --> M2["e_value"]
  C --> M3["alarm"]
```
