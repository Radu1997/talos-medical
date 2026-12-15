# onkorag\research\hypothesis_policy.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\hypothesis_policy.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/hypothesis_policy.py)
Source SHA-256: `ae33dd39dc0025cb546f79043c43652a9eedc9e607d0914736835862dc89c44f`

## Module documentation

Two-domain RAG REINFORCE policy: peer-cohort selection and the full FHIR entity graph.

## FHIRPatientGraph

Defined at [onkorag\research\hypothesis_policy.py:57](C:/Users/radur/Desktop/onkorag/src/onkorag/research/hypothesis_policy.py:57).

### Class documentation

Graph containing every Bundle entry as a node and FHIR references as typed edges.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._resource_key`, `self.adjacency`, `self.edges`, `self.nodes`.

### Method `__init__`

```python
def __init__(self, bundle: dict)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.nodes: dict[str, dict] = {}`
- `self.edges: list[dict] = []`
- `self._resource_key: dict[tuple[str, str], str] = {}`
- Iteration: `(index, entry)` over `enumerate(bundle.get('entry', []))`.
- `resolved = []`
- Iteration: `edge` over `self.edges`.
- `self.edges = resolved`
- `by_code: dict[str, list[str]] = {}`
- Iteration: `(key, node)` over `self.nodes.items()`.
- Iteration: `members` over `by_code.values()`.
- `self.adjacency: dict[str, list[dict]] = {key: [] for key in self.nodes}`
- Iteration: `edge` over `self.edges`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`'; '.join`, `bundle.get`, `by_code.setdefault`, `by_code.setdefault(code.casefold(), []).append`, `by_code.values`, `code.casefold`, `edge['reference'].split`, `entry.get`, `enumerate`, `isinstance`, `len`, `resolved.append`, `resource.get`, `resource.get('meta', {}).get`, `self._resource_key.get`, `self.adjacency[edge['source']].append`, `self.adjacency[edge['target']].append`, `self.edges.append`, `self.nodes.items`, `set`, `sorted`, `str`, `walk`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `ranked_nodes`

```python
def ranked_nodes(self, strategy: str, *, limit: int=30) -> list[dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `priority = EDGE_PRIORITIES.get(strategy, {})`
- `kind_priorities = {'biomarker_chains': {'Observation': 3, 'MolecularSequence': 3, 'DiagnosticReport': 2, 'Specimen': 2, 'Condition': 1.5}, 'pathology_genomics': {'DiagnosticReport': 3, 'Specimen': 3, 'MolecularSequence': 3, 'Observation': 2, 'Condition': 1.5}, 'therapy_timeline': {'Procedure': 3, 'MedicationStatement': 3, 'MedicationRequest': 3, 'Condition': 2, 'Encounter': 2}, 'all_entity_graph': {}}.get(strategy, {})`
- `scored = []`
- Iteration: `(key, node)` over `self.nodes.items()`.
- `scored.sort(key=lambda row: (-row[0], row[1]))`
- `return [row[2] for row in scored[:limit]]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
[row[2] for row in scored[:limit]]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`EDGE_PRIORITIES.get`, `edge['edge_type'].split`, `kind_priorities.get`, `min`, `priority.get`, `scored.append`, `scored.sort`, `self.adjacency.get`, `self.nodes.items`, `sorted`, `sum`, `{'biomarker_chains': {'Observation': 3, 'MolecularSequence': 3, 'DiagnosticReport': 2, 'Specimen': 2, 'Condition': 1.5}, 'pathology_genomics': {'DiagnosticReport': 3, 'Specimen': 3, 'MolecularSequence': 3, 'Observation': 2, 'Condition': 1.5}, 'therapy_timeline': {'Procedure': 3, 'MedicationStatement': 3, 'MedicationRequest': 3, 'Condition': 2, 'Encounter': 2}, 'all_entity_graph': {}}.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["FHIRPatientGraph"]
  C --> M0["__init__"]
  C --> M1["ranked_nodes"]
```

## RAGQuestionPolicy

Defined at [onkorag\research\hypothesis_policy.py:202](C:/Users/radur/Desktop/onkorag/src/onkorag/research/hypothesis_policy.py:202).

### Class documentation

Three independent REINFORCE heads; this adapts RAG actions, not LLM parameters.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 7. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
SCHEMA = 'onkorag.rag-question-policy/v3'
DOMAINS = {'cohort_selection': list(COHORT_ACTIONS), 'biomarker_fhir_graph': list(GRAPH_ACTIONS), 'hypothesis_framing': list(QUESTION_ACTIONS)}
STRATEGY_TEXT = {**COHORT_ACTIONS, **GRAPH_ACTIONS, **QUESTION_ACTIONS}
```


Instance attributes assigned directly in this class: `self.baselines`, `self.feature_names`, `self.field_policy`, `self.history`, `self.pending`, `self.rng`, `self.weights`.

### Method `__init__`

```python
def __init__(self, *, learning_rate: float=0.03, baseline_rate: float=0.1, seed: int=20261020)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not 0 < learning_rate <= 1 or not 0 < baseline_rate <= 1`.
- `self.feature_names = ['bias', 'patient_state_completeness', 'biomarker_count_scaled', 'graph_node_count_scaled']`
- `self.weights = {domain: np.zeros((len(self.feature_names), len(actions)), dtype=np.float64) for domain, actions in self.DOMAINS.items()}`
- `self.baselines = {domain: 0.5 for domain in self.DOMAINS}`
- `self.learning_rate, self.baseline_rate = (learning_rate, baseline_rate)`
- `self.rng = np.random.default_rng(seed)`
- `self.pending: dict[str, dict] = {}`
- `self.history: list[dict] = []`
- `from .field_policy import FieldActionPolicy`
- `self.field_policy = FieldActionPolicy(learning_rate=learning_rate, seed=seed)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid RAG policy-gradient settings')
```


#### Collaborators and side effects

`FieldActionPolicy`, `ValueError`, `len`, `np.random.default_rng`, `np.zeros`, `self.DOMAINS.items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `features`

```python
def features(self, completeness: float, biomarker_count: int, graph_node_count: int) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return np.asarray([1.0, float(np.clip(completeness, 0, 1)), min(max(int(biomarker_count), 0), 50) / 50.0, min(max(int(graph_node_count), 0), 500) / 500.0], dtype=np.float64)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.asarray([1.0, float(np.clip(completeness, 0, 1)), min(max(int(biomarker_count), 0), 50) / 50.0, min(max(int(graph_node_count), 0), 500) / 500.0], dtype=np.float64)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`float`, `int`, `max`, `min`, `np.asarray`, `np.clip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `choose`

```python
def choose(self, domain: str, features: np.ndarray, *, training: bool=True) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `domain not in self.DOMAINS or features.shape != (len(self.feature_names),)`.
- `logits = np.clip(features @ self.weights[domain], -20, 20)`
- `probs = np.exp(logits - logits.max())`
- `probs /= probs.sum()`
- `action_index = int(self.rng.choice(len(self.DOMAINS[domain]), p=probs)) if training else int(np.argmax(probs))`
- `action = self.DOMAINS[domain][action_index]`
- `choice = {'action': action, 'guidance': self.STRATEGY_TEXT[action], 'probability': float(probs[action_index]), 'probabilities': probs.tolist(), 'features': features.tolist()}`
- Conditional branch: `training`.
- `return choice`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
choice
```


Explicitly raised exceptions:

```python
raise ValueError('Unknown RAG policy domain or invalid context')
```


#### Collaborators and side effects

`ValueError`, `features.tolist`, `float`, `int`, `len`, `logits.max`, `np.argmax`, `np.clip`, `np.exp`, `probs.sum`, `probs.tolist`, `self.rng.choice`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `update`

```python
def update(self, rewards: dict[str, float], *, reward_formula: str) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `updates = {}`
- Iteration: `(domain, reward)` over `rewards.items()`.
- `event = {'update': len(self.history) + 1, 'algorithm': 'three-head REINFORCE with running baselines', 'domains': updates, 'reward_formula': reward_formula, 'weight_scope': 'RAG cohort-selection and FHIR graph traversal policies; hosted LLM weights unchanged'}`
- `self.history.append(event)`
- `return event`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
event
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`float`, `len`, `np.asarray`, `np.clip`, `np.outer`, `rewards.items`, `self.DOMAINS[domain].index`, `self.history.append`, `self.pending.pop`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `state`

```python
def state(self) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return {'field_policy': self.field_policy.state(), 'schema': self.SCHEMA, 'domains': {k: list(v) for k, v in self.DOMAINS.items()}, 'feature_names': list(self.feature_names), 'weights': {name: values.tolist() for name, values in self.weights.items()}, 'baselines': dict(self.baselines), 'learning_rate': self.learning_rate, 'baseline_rate': self.baseline_rate, 'history': list(self.history), 'reward_formula': self.history[-1]['reward_formula'] if self.history else 'outcome-driven evaluator required'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'field_policy': self.field_policy.state(), 'schema': self.SCHEMA, 'domains': {k: list(v) for k, v in self.DOMAINS.items()}, 'feature_names': list(self.feature_names), 'weights': {name: values.tolist() for name, values in self.weights.items()}, 'baselines': dict(self.baselines), 'learning_rate': self.learning_rate, 'baseline_rate': self.baseline_rate, 'history': list(self.history), 'reward_formula': self.history[-1]['reward_formula'] if self.history else 'outcome-driven evaluator required'}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`dict`, `list`, `self.DOMAINS.items`, `self.field_policy.state`, `self.weights.items`, `values.tolist`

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
- `from .atomic_io import write_json`
- `write_json(target, self.state())`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `self.state`, `target.parent.mkdir`, `write_json`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `from_state`

```python
def from_state(cls, state: dict) -> 'RAGQuestionPolicy'
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `state.get('schema') == 'onkorag.rag-question-policy/v2'`.
- Conditional branch: `state.get('schema') != cls.SCHEMA or state.get('domains') != cls.DOMAINS`.
- `obj = cls(learning_rate=float(state['learning_rate']), baseline_rate=float(state['baseline_rate']))`
- Conditional branch: `state.get('feature_names') != obj.feature_names`.
- Iteration: `(domain, values)` over `state['weights'].items()`.
- `obj.baselines = {k: float(v) for k, v in state['baselines'].items()}`
- `obj.history = list(state.get('history', []))`
- Conditional branch: `state.get('field_policy')`.
- `return obj`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
obj
```


Explicitly raised exceptions:

```python
raise ValueError('Unsupported RAG question policy artifact')
raise ValueError('RAG question policy feature names do not match')
raise ValueError('RAG question policy weights are invalid')
```


#### Collaborators and side effects

`FieldActionPolicy.restore`, `ValueError`, `cls`, `copy.deepcopy`, `float`, `list`, `np.asarray`, `np.isfinite`, `np.isfinite(arr).all`, `np.zeros`, `np.zeros((4, 4)).tolist`, `state.get`, `state['baselines'].items`, `state['weights'].items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RAGQuestionPolicy"]
  C --> M0["__init__"]
  C --> M1["features"]
  C --> M2["choose"]
  C --> M3["update"]
  C --> M4["state"]
  C --> M5["save"]
  M5 --> M4
  C --> M6["from_state"]
```
