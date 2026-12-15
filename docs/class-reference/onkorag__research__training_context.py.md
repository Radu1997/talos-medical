# onkorag\research\training_context.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\training_context.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/training_context.py)
Source SHA-256: `877b6f588cf686d95728f73994e1cd0898f5de478715d1ec8478d14e78070e7e`

## Module documentation

Bounded, audited prompt packing for prototype training on a 4096-token server.

## BoundedTrainingLLM

Defined at [onkorag\research\training_context.py:8](C:/Users/radur/Desktop/onkorag/src/onkorag/research/training_context.py:8).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, llm, tokenizer, audit, progress)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.llm, self.tokenizer, self.audit, self.progress = (llm, tokenizer, Path(audit), progress)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `count`

```python
def count(self, system, payload)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return len(self.tokenizer.apply_chat_template([{'role': 'system', 'content': system}, {'role': 'user', 'content': '### TASK\n' + json.dumps(payload, separators=(',', ':'), ensure_ascii=False)}], add_generation_prompt=True, enable_thinking=False, return_dict=True)['input_ids'])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
len(self.tokenizer.apply_chat_template([{'role': 'system', 'content': system}, {'role': 'user', 'content': '### TASK\n' + json.dumps(payload, separators=(',', ':'), ensure_ascii=False)}], add_generation_prompt=True, enable_thinking=False, return_dict=True)['input_ids'])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`json.dumps`, `len`, `self.tokenizer.apply_chat_template`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_text`

```python
def complete_text(self, system, user)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self._complete(system, user, text_mode=True)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._complete(system, user, text_mode=True)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self._complete`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_json`

```python
def complete_json(self, system, user)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self._complete(system, user, text_mode=False)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._complete(system, user, text_mode=False)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self._complete`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_complete`

```python
def _complete(self, system, user, *, text_mode)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `payload = json.loads(user.split('### TASK\n', 1)[-1])`
- `payload = copy.deepcopy(payload)`
- Conditional branch: `len(payload.get('field_seeds', [])) > 1`.
- Conditional branch: `'available_variables' in payload and 'hypotheses' in payload`.
- `self.progress(request_field=payload.get('field'), request_status='packing', request_stage=payload.get('request_stage', 'text' if text_mode else 'structured_study'), hypothesis_component=payload.get('hypothesis_component'), retry_reason=None)`
- Conditional branch: `text_mode and payload.get('request_stage') in {'field_draft', 'investigation'}`.
- `def compact(obj):     if isinstance(obj, list):         return [compact(x) for x in obj]     if not isinstance(obj, dict):         return obj     return {k: dict(sha256=hashlib.sha256(str(v).encode()).hexdigest(), length=len(str(v))) if k in {'observedSeq', 'referenceSeq'} else compact(v) for k, v in obj.items() if k not in {'features', 'probabilities', 'probability', 'meta', 'text', 'identifier'} or (k == 'text' and 'resourceType' not in obj)}`
- `payload = compact(payload)`
- Conditional branch: `not payload.get('field') and len(payload.get('field_seeds', [])) == 1`.
- Iteration: `key` over `['patient', 'patient_fhir_bundle']`.
- Conditional branch: `'parent_results' in payload`.
- `payload['context_scope'] = 'Bounded excerpts; omitted information is unknown, never negative. No inference from an absent excerpt.'`
- `omissions = []`
- Iteration: `key` over `['evidence', 'sources', 'evidence_passages', 'retrieved_evidence']`.
- Repeated execution while `self.count(system, payload) > 3000`.
- Context-managed execution: `self.audit.open('a', encoding='utf-8')`.
- `client = copy.copy(self.llm)`
- `stage = payload.get('request_stage', '')`
- `output_limit = (768 if stage == 'medication_dose' else 128 if stage in {'investigation', 'hypothesis', 'study_design'} else 256) if text_mode else 1024`
- Conditional branch: `hasattr(client, 'max_tokens')`.
- Conditional branch: `hasattr(client, 'transport_attempts') or hasattr(client, '_request')`.
- `system = system.replace('complete de-identified clinical FHIR Bundle', 'bounded de-identified clinical context')`
- `self.progress(retry_reason=None, provider_status=None)`
- Iteration: `attempt` over `range(3)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'fields': rows}
{'designs': []}
{'designs': designs}
'UNRESOLVED: Provider context budget cannot contain the essential question.'
{'designs': [], 'fields': [], 'generation_error': 'prompt_budget_exceeded'}
response
'UNRESOLVED: Provider could not produce a complete answer (' + e.code + ').'
{'fields': [], 'citations': [], 'generation_error': e.code}
```


Explicitly raised exceptions:

```python
raise
```


#### Collaborators and side effects

`b.get`, `bounded`, `client.complete_text if text_mode else client.complete_json`, `compact`, `copy.copy`, `copy.deepcopy`, `designs.extend`, `e.get`, `e.get('resource', {}).get`, `f.write`, `facts.get`, `getattr`, `hasattr`, `hypothesis.get`, `isinstance`, `json.dumps`, `json.loads`, `len`, `max`, `min`, `next`, `omissions.append`, `part.pop`, `payload.get`, `payload.get('current_careplan_field_state', {}).get`, `payload.pop`, `payload.update`, `payload['executed_study_summaries'].pop`, `payload['field_seeds'][0].get`, `payload['parent_results'].items`, `payload[k].pop`, `range`, `result.get`, `round`, `rows.extend`, `s.get`, `s.get('sqlite_execution', {}).get`, `self.audit.open`, `self.complete_json`, `self.complete_json(system, '### TASK\n' + json.dumps(part)).get`, `self.count`, `self.progress`, `state.get`, `state.pop`, `state[section].pop`, `str`, `study.get`, `study_summary`, `summaries.append`, `system.replace`, `time.monotonic`, `time.sleep`, `type`, `user.split`, `x.get`, `{'study_id': x.get('study_id'), 'execution_id': x.get('execution_id'), 'question': study.get('question'), 'verdict': study.get('association_verdict'), 'endpoint': x.get('endpoint'), 'arm_A_n': x.get('matched_n'), 'arm_B_n': x.get('comparator_n'), 'difference': x.get('rate_difference'), 'interval': x.get('rate_difference_interval'), 'equivalence': x.get('equivalence'), 'passage': x.get('evidence_passage')}.items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["BoundedTrainingLLM"]
  C --> M0["__init__"]
  C --> M1["count"]
  C --> M2["complete_text"]
  M2 --> M4
  C --> M3["complete_json"]
  M3 --> M4
  C --> M4["_complete"]
  M4 --> M3
  M4 --> M1
```
