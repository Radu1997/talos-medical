# onkorag\agent\mock.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\agent\mock.py](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/mock.py)
Source SHA-256: `ecec0fca6b797cce8ddf7f08bf9c7d7424033505cad5f2f0c60903430908e5d0`

## Module documentation

Deterministic stand-in for the LLM that follows the agent protocol. Lets the whole agent run
offline and in tests. It selects tools from tool_hints, recurses once on actionability questions,
answers extractively, and can be told to over-reach (propose therapies outside the conformal set)
or hallucinate (to exercise the validator and the claim filter).

## MockAgentLLM

Defined at [onkorag\agent\mock.py:17](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/mock.py:17).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 6. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.rng`.

### Method `__init__`

```python
def __init__(self, overreach: bool=False, hallucinations: list[str] | None=None, hallucination_rate: float=0.0, seed: int=0)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.overreach, self.hall, self.rate = (overreach, hallucinations or [], hallucination_rate)`
- `self.rng = np.random.default_rng(seed)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.random.default_rng`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_json`

```python
def complete_json(self, system: str, user: str) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `p = json.loads(user.split('### TASK\n', 1)[1])`
- Conditional branch: `'available_variables' in p and 'hypotheses' in p`.
- Conditional branch: `'field_seeds' in p`.
- Conditional branch: `'available_variables' in p and 'hypotheses' in p`.
- Conditional branch: `'field_prompts' in p`.
- `return self._synth(p) if 'allowed_therapies' in p else self._node(p)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'designs': [{'hypothesis_id': h['id'], 'exposure': 'biomarker_match', 'comparator': 'no matching biomarker', 'outcome': 'field_populated', 'analysis': 'descriptive_binary'} for h in p['hypotheses']]}
{'fields': rows}
self._fields(p)
self._synth(p) if 'allowed_therapies' in p else self._node(p)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`json.loads`, `rows.append`, `self._fields`, `self._node`, `self._synth`, `user.split`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_fields`

```python
def _fields(self, p: dict) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `evidence = p.get('evidence', [])`
- `fields = []`
- Iteration: `prompt` over `p.get('field_prompts', [])`.
- `return {'fields': fields}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'fields': fields}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_first_sentence`, `e.get`, `fields.append`, `label.split`, `next`, `p.get`, `set`, `value.append`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_args`

```python
def _args(self, tool: str, p: dict) -> dict | None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `h = p['hints']`
- Conditional branch: `tool == 'guideline_search'`.
- Conditional branch: `tool == 'actionability_lookup' and h.get('gene')`.
- Conditional branch: `tool == 'cohort_stats' and h.get('entity')`.
- Conditional branch: `tool == 'trial_search' and h.get('gene')`.
- Conditional branch: `tool == 'variant_effect' and h.get('gene') and h.get('hgvs_p')`.
- `return None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'query': p['question'], 'entity': h.get('entity')} if h.get('entity') else {'query': p['question']}
{'gene': h['gene'], 'alteration': h.get('hgvs_p', ''), 'entity': h.get('entity')}
{'entity': h['entity'], 'stage': h.get('stage', '')}
{'condition': h.get('icd10', h.get('entity')), 'term': f"{h['gene']} {h.get('hgvs_p', '')}"}
{'gene': h['gene'], 'hgvs_p': h['hgvs_p']}
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`h.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_node`

```python
def _node(self, p: dict) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `avail = {t['name'] for t in p['tools']}`
- Conditional branch: `p.get('step', 0) == 0`.
- `claims = [{'text': _first_sentence(e['text']), 'citations': [{'id': e['id'], 'exact_passage': _first_sentence(e['text']), 'rationale': 'Exact extract from the retrieved source.'}]} for e in p['evidence'][:3]]`
- `return {'claims': claims, 'done': True}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'tool_calls': calls, 'subprompts': subs, 'claims': [], 'done': False}
{'claims': claims, 'done': True}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_first_sentence`, `h.get`, `p.get`, `self._args`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_synth`

```python
def _synth(self, p: dict) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `ev = p['evidence']`
- `opts = []`
- Iteration: `(rank, lab)` over `enumerate(p['allowed_therapies'], 1)`.
- Conditional branch: `self.overreach`.
- `return {'options': opts, 'open_questions': []}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'options': opts, 'open_questions': []}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_first_sentence`, `claims.append`, `enumerate`, `lab.split`, `len`, `next`, `opts.append`, `seen.add`, `self.rng.random`, `set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["MockAgentLLM"]
  C --> M0["__init__"]
  C --> M1["complete_json"]
  M1 --> M2
  M1 --> M4
  M1 --> M5
  C --> M2["_fields"]
  C --> M3["_args"]
  C --> M4["_node"]
  M4 --> M3
  C --> M5["_synth"]
```
