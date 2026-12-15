# onkorag\learning\subprompt_policy.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\learning\subprompt_policy.py](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/subprompt_policy.py)
Source SHA-256: `2d8713703908f42188dd92997471d37236e52c457cf3c6fd93da0d54f9e6347a`

## Module documentation

Learn a field-prompt routing policy from paired synthetic CarePlan field targets.

This policy orders the existing root/activity/therapy prompts. It does not update
LLM parameters and does not decide whether a clinical statement is true.

## SubpromptPolicy

Defined at [onkorag\learning\subprompt_policy.py:11](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/subprompt_policy.py:11).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.bias`, `self.feature_names`, `self.history`, `self.prompt_paths`, `self.weights`.

### Method `__init__`

```python
def __init__(self, feature_names: list[str], prompt_paths: list[str])
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not feature_names or not prompt_paths or len(set(prompt_paths)) != len(prompt_paths)`.
- `self.feature_names = list(feature_names)`
- `self.prompt_paths = list(prompt_paths)`
- `self.weights = np.zeros((len(feature_names), len(prompt_paths)), dtype=np.float32)`
- `self.bias = np.full(len(prompt_paths), 0.5, dtype=np.float32)`
- `self.history: list[dict] = []`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Feature and unique prompt path names are required')
```


#### Collaborators and side effects

`ValueError`, `len`, `list`, `np.full`, `np.zeros`, `set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fit`

```python
def fit(self, X, targets, *, epochs=12, learning_rate=0.035, fill_reward=2.5, sample_weight=None, seed=20261018)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `X = np.asarray(X, dtype=np.float32)`
- `Y = np.asarray(targets, dtype=np.float32)`
- Conditional branch: `X.ndim != 2 or Y.shape != (X.shape[0], len(self.prompt_paths))`.
- Conditional branch: `X.shape[1] != len(self.feature_names) or not np.isfinite(X).all() or (not np.isfinite(Y).all())`.
- Conditional branch: `((Y < 0) | (Y > 1)).any() or epochs < 1 or learning_rate <= 0 or (fill_reward < 1)`.
- `sample_weight = np.ones(len(X), dtype=np.float32) if sample_weight is None else np.asarray(sample_weight, dtype=np.float32)`
- Conditional branch: `sample_weight.shape != (len(X),) or not np.isfinite(sample_weight).all() or (sample_weight < 0).any()`.
- `self.weights.fill(0)`
- `self.bias.fill(0.5)`
- `self.history = []`
- `rng = np.random.default_rng(seed)`
- Iteration: `epoch` over `range(epochs)`.
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

```python
raise ValueError('Subprompt training matrices do not match configured features/fields')
raise ValueError('Invalid subprompt training values')
raise ValueError('Invalid subprompt policy settings')
raise ValueError('Invalid donor weights')
```


#### Collaborators and side effects

`((Y < 0) | (Y > 1)).any`, `(2.0 * scale * error * sample_weight[i]).astype`, `(pred & positive).sum`, `(sample_weight < 0).any`, `ValueError`, `float`, `int`, `len`, `max`, `np.asarray`, `np.clip`, `np.count_nonzero`, `np.isfinite`, `np.isfinite(X).all`, `np.isfinite(Y).all`, `np.isfinite(sample_weight).all`, `np.mean`, `np.ones`, `np.outer`, `np.random.default_rng`, `np.where`, `positive.sum`, `pred.sum`, `range`, `rng.permutation`, `self.bias.fill`, `self.history.append`, `self.predict_scores`, `self.weights.fill`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `predict_scores`

```python
def predict_scores(self, X)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `X = np.asarray(X, dtype=np.float32)`
- Conditional branch: `X.ndim != 2 or X.shape[1] != len(self.feature_names) or (not np.isfinite(X).all())`.
- `return np.clip(X @ self.weights + self.bias, 0, 1)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.clip(X @ self.weights + self.bias, 0, 1)
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid subprompt inference matrix')
```


#### Collaborators and side effects

`ValueError`, `len`, `np.asarray`, `np.clip`, `np.isfinite`, `np.isfinite(X).all`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `state`

```python
def state(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return {'schema': 'onkorag.subprompt-policy/v1', 'feature_names': self.feature_names, 'prompt_paths': self.prompt_paths, 'weights': self.weights.tolist(), 'bias': self.bias.tolist(), 'history': self.history, 'weight_scope': 'field-prompt priority only; hosted LLM weights unchanged'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'schema': 'onkorag.subprompt-policy/v1', 'feature_names': self.feature_names, 'prompt_paths': self.prompt_paths, 'weights': self.weights.tolist(), 'bias': self.bias.tolist(), 'history': self.history, 'weight_scope': 'field-prompt priority only; hosted LLM weights unchanged'}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.bias.tolist`, `self.weights.tolist`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `from_state`

```python
def from_state(cls, state)
```

Decorators: `classmethod`.

Restore a validated policy artifact for inference-time prompt ordering.

#### Implementation behavior

- Conditional branch: `state.get('schema') != 'onkorag.subprompt-policy/v1'`.
- `policy = cls(state.get('feature_names', []), state.get('prompt_paths', []))`
- `weights = np.asarray(state.get('weights'), dtype=np.float32)`
- `bias = np.asarray(state.get('bias'), dtype=np.float32)`
- Conditional branch: `weights.shape != policy.weights.shape or bias.shape != policy.bias.shape`.
- Conditional branch: `not np.isfinite(weights).all() or not np.isfinite(bias).all()`.
- `policy.weights = weights`
- `policy.bias = bias`
- `policy.history = list(state.get('history', []))`
- `return policy`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
policy
```


Explicitly raised exceptions:

```python
raise ValueError('Unsupported subprompt policy artifact')
raise ValueError('Subprompt policy parameter shapes do not match its names')
raise ValueError('Subprompt policy contains non-finite parameters')
```


#### Collaborators and side effects

`ValueError`, `cls`, `list`, `np.asarray`, `np.isfinite`, `np.isfinite(bias).all`, `np.isfinite(weights).all`, `state.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["SubpromptPolicy"]
  C --> M0["__init__"]
  C --> M1["fit"]
  M1 --> M2
  C --> M2["predict_scores"]
  C --> M3["state"]
  C --> M4["from_state"]
```
