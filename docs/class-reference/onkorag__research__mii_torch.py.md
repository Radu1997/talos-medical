# onkorag\research\mii_torch.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\mii_torch.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/mii_torch.py)
Source SHA-256: `1b80cf858779e943b430f2b8a58ce0127ac3f48049fbfd1729945a11f21b814a`

## Module documentation

PyTorch adapter for MII FHIR bundle encoding and paired CarePlan retrieval.

## MIIClinicalTorchAdapter

Defined at [onkorag\research\mii_torch.py:88](C:/Users/radur/Desktop/onkorag/src/onkorag/research/mii_torch.py:88).

### Class documentation

Learned dual encoder; retrievable plans are explicitly prototype references.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 8. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.bundle_projection`, `self.careplan_projection`, `self.device`, `self.trained`.

### Method `__init__`

```python
def __init__(self, *, dimensions: int=2048, projection_size: int=96, checkpoint: str | Path | None=None, seed: int=20261020)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Protected execution with handlers for ImportError.
- `self.torch, self.dimensions, self.projection_size = (torch, dimensions, projection_size)`
- `torch.manual_seed(seed)`
- `self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')`
- `self.bundle_projection = nn.Linear(dimensions, projection_size, bias=False).to(self.device)`
- `self.careplan_projection = nn.Linear(dimensions, projection_size, bias=False).to(self.device)`
- `self.trained = False`
- Conditional branch: `checkpoint`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise RuntimeError('Install the optional torch dependency for the MII adapter') from exc
```


#### Collaborators and side effects

`RuntimeError`, `nn.Linear`, `nn.Linear(dimensions, projection_size, bias=False).to`, `self.load`, `torch.cuda.is_available`, `torch.device`, `torch.manual_seed`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_tensor`

```python
def _tensor(self, values)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.torch.as_tensor(values, dtype=self.torch.float32, device=self.device)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.torch.as_tensor(values, dtype=self.torch.float32, device=self.device)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.torch.as_tensor`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_project_bundles`

```python
def _project_bundles(self, bundles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `raw = self._tensor(np.stack([bundle_features(b, self.dimensions) for b in bundles]))`
- `return self.torch.nn.functional.normalize(self.bundle_projection(raw), dim=-1)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.torch.nn.functional.normalize(self.bundle_projection(raw), dim=-1)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`bundle_features`, `np.stack`, `self._tensor`, `self.bundle_projection`, `self.torch.nn.functional.normalize`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `rank`

```python
def rank(self, query_bundle: dict, candidates: list[dict], *, limit: int=10) -> list[tuple[int, float]]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not candidates or limit < 1`.
- `self.bundle_projection.eval()`
- Context-managed execution: `self.torch.no_grad()`.
- `return [(int(i), float(v)) for i, v in zip(indices.cpu(), values.cpu())]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
[]
[(int(i), float(v)) for i, v in zip(indices.cpu(), values.cpu())]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(query @ matrix.T).squeeze`, `float`, `indices.cpu`, `int`, `len`, `min`, `self._project_bundles`, `self.bundle_projection.eval`, `self.torch.no_grad`, `self.torch.topk`, `values.cpu`, `zip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fit`

```python
def fit(self, train_pairs: list[dict], validation_pairs: list[dict], *, epochs: int=12, batch_size: int=64, learning_rate: float=0.001, temperature: float=0.12) -> list[dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `torch = self.torch`
- Conditional branch: `not train_pairs or not validation_pairs or epochs < 1 or (batch_size < 2)`.
- `tx = self._tensor(np.stack([bundle_features(p['bundle'], self.dimensions) for p in train_pairs]))`
- `ty = self._tensor(np.stack([careplan_features(p['careplan'], self.dimensions) for p in train_pairs]))`
- `vx = self._tensor(np.stack([bundle_features(p['bundle'], self.dimensions) for p in validation_pairs]))`
- `vy = self._tensor(np.stack([careplan_features(p['careplan'], self.dimensions) for p in validation_pairs]))`
- `optimizer = torch.optim.AdamW(list(self.bundle_projection.parameters()) + list(self.careplan_projection.parameters()), lr=learning_rate)`
- `history = []`
- Iteration: `epoch` over `range(1, epochs + 1)`.
- `self.trained = True`
- `return history`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
history
```


Explicitly raised exceptions:

```python
raise ValueError('Training requires train and validation pairs and valid settings')
```


#### Collaborators and side effects

`(x * y).sum`, `(x * y).sum(dim=-1).mean`, `(x * y).sum(dim=-1).mean().cpu`, `ValueError`, `bundle_features`, `careplan_features`, `float`, `history.append`, `len`, `list`, `loss.backward`, `loss.detach`, `loss.detach().cpu`, `losses.append`, `np.mean`, `np.stack`, `optimizer.step`, `optimizer.zero_grad`, `range`, `self._tensor`, `self.bundle_projection`, `self.bundle_projection.eval`, `self.bundle_projection.parameters`, `self.bundle_projection.train`, `self.careplan_projection`, `self.careplan_projection.eval`, `self.careplan_projection.parameters`, `self.careplan_projection.train`, `torch.arange`, `torch.nn.functional.cross_entropy`, `torch.nn.functional.normalize`, `torch.no_grad`, `torch.optim.AdamW`, `torch.randperm`, `val_loss.cpu`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `predict_careplan`

```python
def predict_careplan(self, bundle: dict, train_pairs: list[dict]) -> tuple[dict, dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `ranked = self.rank(bundle, [p['bundle'] for p in train_pairs], limit=1)`
- Conditional branch: `not ranked`.
- `index, score = ranked[0]`
- `plan = json.loads(json.dumps(train_pairs[index]['careplan']))`
- `patient = next((entry.get('resource', {}) for entry in bundle.get('entry', []) if entry.get('resource', {}).get('resourceType') == 'Patient'), {})`
- `patient_ref = f"Patient/{patient['id']}" if patient.get('id') else None`
- Conditional branch: `patient_ref`.
- `plan['id'] = 'retrieved-conditional-therapy-plan'`
- `plan['title'] = 'Evidence-linked conditional MTB CarePlan'`
- `return (plan, {'retrieved_training_case': train_pairs[index]['case_id'], 'cosine_similarity': score, 'output_kind': 'nearest_neighbor_synthetic_careplan_retrieval_baseline'})`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(plan, {'retrieved_training_case': train_pairs[index]['case_id'], 'cosine_similarity': score, 'output_kind': 'nearest_neighbor_synthetic_careplan_retrieval_baseline'})
```


Explicitly raised exceptions:

```python
raise ValueError('No training cohort candidates are available')
```


#### Collaborators and side effects

`ValueError`, `bundle.get`, `entry.get`, `entry.get('resource', {}).get`, `json.dumps`, `json.loads`, `next`, `patient.get`, `plan.get`, `resource.get`, `self.rank`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `save`

```python
def save(self, path: str | Path) -> None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `target = Path(path)`
- `target.parent.mkdir(parents=True, exist_ok=True)`
- `self.torch.save({'schema': 'onkorag.mii-torch-adapter/v1', 'dimensions': self.dimensions, 'projection_size': self.projection_size, 'bundle_projection': self.bundle_projection.state_dict(), 'careplan_projection': self.careplan_projection.state_dict(), 'trained': self.trained}, target)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `self.bundle_projection.state_dict`, `self.careplan_projection.state_dict`, `self.torch.save`, `target.parent.mkdir`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `load`

```python
def load(self, path: str | Path) -> None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `state = self.torch.load(path, map_location=self.device, weights_only=True)`
- Conditional branch: `state.get('schema') != 'onkorag.mii-torch-adapter/v1' or state.get('dimensions') != self.dimensions or state.get('projection_size') != self.projection_size`.
- `self.bundle_projection.load_state_dict(state['bundle_projection'])`
- `self.careplan_projection.load_state_dict(state['careplan_projection'])`
- `self.trained = bool(state.get('trained'))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('MII Torch checkpoint schema or dimensions do not match')
```


#### Collaborators and side effects

`ValueError`, `bool`, `self.bundle_projection.load_state_dict`, `self.careplan_projection.load_state_dict`, `self.torch.load`, `state.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["MIIClinicalTorchAdapter"]
  C --> M0["__init__"]
  M0 --> M7
  C --> M1["_tensor"]
  C --> M2["_project_bundles"]
  M2 --> M1
  C --> M3["rank"]
  M3 --> M2
  C --> M4["fit"]
  M4 --> M1
  C --> M5["predict_careplan"]
  M5 --> M3
  C --> M6["save"]
  C --> M7["load"]
```
