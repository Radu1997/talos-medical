# onkorag\research\field_policy.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\field_policy.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/field_policy.py)
Source SHA-256: `7aafc0f9f7bf0c86d3aedcb892861f67571caf3258bce732c32c5a7266d404f0`

## Module documentation

Bounded, contextual per-field REINFORCE actions; no target values in state.

## EmbeddingCache

Defined at [onkorag\research\field_policy.py:46](C:/Users/radur/Desktop/onkorag/src/onkorag/research/field_policy.py:46).

### Class documentation

Content and encoder-weight keyed in-memory cache, shared across epochs.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.values`.

### Method `__init__`

```python
def __init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.values = {}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `get`

```python
def get(self, bundle, adapter=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `revision = 'mii-hashed-features-v1/2048'`
- Conditional branch: `adapter is not None`.
- `key = hashlib.sha256((revision + json.dumps(bundle, sort_keys=True)).encode()).hexdigest()`
- Conditional branch: `key not in self.values`.
- `return (self.values[key].copy(), key)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(self.values[key].copy(), key)
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid patient embedding')
```


#### Collaborators and side effects

`(revision + json.dumps(bundle, sort_keys=True)).encode`, `ValueError`, `adapter._project_bundles`, `adapter._project_bundles([bundle])[0].detach`, `adapter._project_bundles([bundle])[0].detach().cpu`, `adapter._project_bundles([bundle])[0].detach().cpu().numpy`, `adapter.bundle_projection.weight.detach`, `adapter.bundle_projection.weight.detach().cpu`, `adapter.bundle_projection.weight.detach().cpu().numpy`, `adapter.bundle_projection.weight.detach().cpu().numpy().tobytes`, `adapter.torch.no_grad`, `bundle_features`, `hashlib.sha256`, `hashlib.sha256((revision + json.dumps(bundle, sort_keys=True)).encode()).hexdigest`, `hashlib.sha256(adapter.bundle_projection.weight.detach().cpu().numpy().tobytes()).hexdigest`, `json.dumps`, `np.asarray`, `np.isfinite`, `np.isfinite(vector).all`, `self.values[key].copy`, `vector.copy`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["EmbeddingCache"]
  C --> M0["__init__"]
  C --> M1["get"]
```

## FieldActionPolicy

Defined at [onkorag\research\field_policy.py:72](C:/Users/radur/Desktop/onkorag/src/onkorag/research/field_policy.py:72).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 6. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.baselines`, `self.learning_rate`, `self.rng`, `self.weights`.

### Method `__init__`

```python
def __init__(self, learning_rate=0.03, seed=20261023)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.learning_rate = learning_rate`
- `self.weights = {}`
- `self.baselines = {}`
- `self.rng = np.random.default_rng(seed)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.random.default_rng`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `features`

```python
def features(self, embedding, field, treatment_line, missing, evidence, step)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `field not in FIELDS`.
- `gaps = np.zeros(32)`
- Iteration: `gap` over `missing`.
- `onehot = np.zeros(len(FIELDS))`
- `onehot[FIELDS.index(field)] = 1`
- `line = float(treatment_line) if treatment_line is not None else 0.0`
- `x = np.concatenate(([1.0], embedding, onehot, gaps, [min(line, 20) / 20, float(treatment_line is None), min(len(missing), 20) / 20, min(len(evidence), 50) / 50, float(any((e.get('source_type') == 'synthetic_careplan' for e in evidence))), float(any((e.get('text') for e in evidence))), step / 3]))`
- Conditional branch: `not np.isfinite(x).all()`.
- `return x`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
x
```


Explicitly raised exceptions:

```python
raise ValueError('Unknown careplan field')
raise ValueError('Non-finite field policy state')
```


#### Collaborators and side effects

`FIELDS.index`, `ValueError`, `any`, `e.get`, `float`, `hashlib.sha256`, `hashlib.sha256(str(gap).encode()).hexdigest`, `int`, `len`, `min`, `np.concatenate`, `np.isfinite`, `np.isfinite(x).all`, `np.zeros`, `str`, `str(gap).encode`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `choose`

```python
def choose(self, x, field, available, *, training=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `available = set(available)`
- Conditional branch: `not available or not available.issubset(ACTIONS)`.
- `weights = self.weights.get(str(len(x)), np.zeros((len(x), len(ACTIONS))))`
- `logits = np.clip(x @ weights, -20, 20)`
- `mask = np.array([a in available for a in ACTIONS])`
- `logits[~mask] = -np.inf`
- `probs = np.exp(logits - logits.max())`
- `probs /= probs.sum()`
- `i = int(self.rng.choice(len(ACTIONS), p=probs)) if training else int(probs.argmax())`
- `return dict(field=field, action=ACTIONS[i], features=x.tolist(), probabilities=probs.tolist(), training=training)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
dict(field=field, action=ACTIONS[i], features=x.tolist(), probabilities=probs.tolist(), training=training)
```


Explicitly raised exceptions:

```python
raise ValueError('Action mask must contain known available actions')
```


#### Collaborators and side effects

`ValueError`, `available.issubset`, `dict`, `int`, `len`, `logits.max`, `np.array`, `np.clip`, `np.exp`, `np.zeros`, `probs.argmax`, `probs.sum`, `probs.tolist`, `self.rng.choice`, `self.weights.get`, `set`, `str`, `x.tolist`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `update`

```python
def update(self, traces, before, after)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `updates = []`
- Iteration: `field` over `sorted({t['field'] for t in traces if t['training']})`.
- `return updates`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
updates
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`ACTIONS.index`, `after.get`, `before.get`, `dict`, `float`, `len`, `np.array`, `np.clip`, `np.outer`, `np.zeros`, `post.get`, `pre.get`, `self.baselines.get`, `self.weights.setdefault`, `sorted`, `str`, `updates.append`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `state`

```python
def state(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return dict(schema='field-actions/v1', actions=list(ACTIONS), fields=list(FIELDS), learning_rate=self.learning_rate, weights={k: v.tolist() for k, v in self.weights.items()}, baselines=self.baselines.copy(), rng=self.rng.bit_generator.state)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
dict(schema='field-actions/v1', actions=list(ACTIONS), fields=list(FIELDS), learning_rate=self.learning_rate, weights={k: v.tolist() for k, v in self.weights.items()}, baselines=self.baselines.copy(), rng=self.rng.bit_generator.state)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`dict`, `list`, `self.baselines.copy`, `self.weights.items`, `v.tolist`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `restore`

```python
def restore(cls, state)
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `state.get('schema') != 'field-actions/v1' or state.get('actions') != list(ACTIONS) or state.get('fields') != list(FIELDS)`.
- `obj = cls(state['learning_rate'])`
- Iteration: `(k, v)` over `state['weights'].items()`.
- `obj.baselines = dict(state['baselines'])`
- `obj.rng.bit_generator.state = state['rng']`
- `return obj`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
obj
```


Explicitly raised exceptions:

```python
raise ValueError('Incompatible field action policy')
raise ValueError('Invalid action weights')
```


#### Collaborators and side effects

`ValueError`, `cls`, `dict`, `int`, `len`, `list`, `np.asarray`, `np.isfinite`, `np.isfinite(a).all`, `state.get`, `state['weights'].items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["FieldActionPolicy"]
  C --> M0["__init__"]
  C --> M1["features"]
  C --> M2["choose"]
  C --> M3["update"]
  C --> M4["state"]
  C --> M5["restore"]
```
