# onkorag\integrations\physics_env.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\integrations\physics_env.py](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/physics_env.py)
Source SHA-256: `65b20a19ce1e20b719e86458e2862063762bac1d0b1797466e38e07e8e2c1810`

## Module documentation

Multi-fidelity simulation environment for covalent analog design.

The environment evaluates a candidate set with a cheap oracle, escalates the top
k to an expensive physics oracle, and returns a ranked history. Oracles are
injected: a mock for tests, or adapters for Boltz, xTB and FEP in real use.

## MockOracle

Defined at [onkorag\integrations\physics_env.py:15](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/physics_env.py:15).

### Class documentation

Deterministic oracle for tests and dry runs.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.calls`, `self.scale`.

### Method `__init__`

```python
def __init__(self, scale=1.0)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.scale = scale`
- `self.calls = 0`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `cheap`

```python
def cheap(self, smiles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.calls += 1`
- `length = len(smiles)`
- `return {'binding_proxy': -0.5 - length % 7 * 0.1, 'reactivity': 2.0 + 0.5 * (length % 3), 'physchem_ok': length % 4 != 0}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'binding_proxy': -0.5 - length % 7 * 0.1, 'reactivity': 2.0 + 0.5 * (length % 3), 'physchem_ok': length % 4 != 0}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `expensive`

```python
def expensive(self, smiles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.calls += 1`
- `return {'affinity_log10_uM': -1.0 - len(smiles) % 5 * 0.1, 'barrier_kcal': 18.0 + len(smiles) % 4}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'affinity_log10_uM': -1.0 - len(smiles) % 5 * 0.1, 'barrier_kcal': 18.0 + len(smiles) % 4}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["MockOracle"]
  C --> M0["__init__"]
  C --> M1["cheap"]
  C --> M2["expensive"]
```

## PhysicsEnvironment

Defined at [onkorag\integrations\physics_env.py:37](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/physics_env.py:37).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._cache`, `self.budget`, `self.calls`, `self.cheap_oracle`, `self.expensive_oracle`, `self.history`, `self.top_k`, `self.weights`.

### Method `__init__`

```python
def __init__(self, cheap_oracle, expensive_oracle, *, top_k=3, budget=40, weights=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cheap_oracle = cheap_oracle`
- `self.expensive_oracle = expensive_oracle`
- Conditional branch: `not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1`.
- Conditional branch: `not isinstance(budget, int) or isinstance(budget, bool) or budget < 1`.
- `self.top_k = top_k`
- `self.budget = budget`
- `self.weights = weights or {'binding': 0.5, 'reactivity': 0.3, 'physchem': 0.2}`
- `self.calls = 0`
- `self.history = []`
- `self._cache = {}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('top_k must be a positive integer')
raise ValueError('budget must be a positive integer')
```


#### Collaborators and side effects

`ValueError`, `isinstance`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_spend`

```python
def _spend(self, amount=1)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.calls += amount`
- Conditional branch: `self.calls > self.budget`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise RuntimeError('oracle budget exceeded')
```


#### Collaborators and side effects

`RuntimeError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `evaluate`

```python
def evaluate(self, candidates)
```

Decorators: none.

Return ranked rows; cheap for all, expensive for the top k.

#### Implementation behavior

- Conditional branch: `not isinstance(candidates, list) or not candidates`.
- `rows = []`
- Iteration: `smiles` over `candidates`.
- `ranked = sorted(rows, key=lambda row: (-row['reward'], row['smiles']))`
- Iteration: `row` over `ranked[:self.top_k]`.
- `ranked = sorted(rows, key=lambda row: (-self._final_reward(row), row['smiles']))`
- `self.history.extend((dict(row) for row in ranked))`
- `return ranked`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
ranked
```


Explicitly raised exceptions:

```python
raise ValueError('candidates must be a non-empty list')
raise ValueError('each candidate must be a non-empty SMILES string')
```


#### Collaborators and side effects

`ValueError`, `dict`, `isinstance`, `rows.append`, `self._reward`, `self._spend`, `self.cheap_oracle.cheap`, `self.expensive_oracle.expensive`, `self.history.extend`, `smiles.strip`, `sorted`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_reward`

```python
def _reward(self, cheap)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `binding = _finite(cheap.get('binding_proxy'), 'binding_proxy')`
- `reactivity = _finite(cheap.get('reactivity'), 'reactivity')`
- `physchem = 1.0 if cheap.get('physchem_ok') else 0.0`
- `return self.weights['binding'] * -binding + self.weights['reactivity'] * reactivity / 5.0 + self.weights['physchem'] * physchem`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.weights['binding'] * -binding + self.weights['reactivity'] * reactivity / 5.0 + self.weights['physchem'] * physchem
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_finite`, `cheap.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_final_reward`

```python
def _final_reward(self, row)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `row['expensive'] is None`.
- `affinity = _finite(row['expensive'].get('affinity_log10_uM'), 'affinity_log10_uM')`
- `barrier = row['expensive'].get('barrier_kcal')`
- `bonus = 0.0`
- Conditional branch: `isinstance(barrier, (int, float)) and (not isinstance(barrier, bool)) and math.isfinite(barrier)`.
- `return row['reward'] + 0.5 * -affinity + bonus`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
row['reward']
row['reward'] + 0.5 * -affinity + bonus
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_finite`, `float`, `isinstance`, `math.isfinite`, `row['expensive'].get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PhysicsEnvironment"]
  C --> M0["__init__"]
  C --> M1["_spend"]
  C --> M2["evaluate"]
  M2 --> M3
  M2 --> M1
  C --> M3["_reward"]
  C --> M4["_final_reward"]
```
