# onkorag\development\supervisor.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\supervisor.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/supervisor.py)
Source SHA-256: `5c92ee13bd78c75b1972bda918511c5b84a90bcff2864a0e28ca4b56d9520bfa`

## Module documentation

Bounded, model-backed orchestration decisions with durable audit records.

The supervisor proposes one action. Controller and SpecialistHarness retain all
execution, scope, test and rollback authority. No hidden reasoning is requested.

## ExternalSupervisor

Defined at [onkorag\development\supervisor.py:102](C:/Users/radur/Desktop/onkorag/src/onkorag/development/supervisor.py:102).

### Class documentation

ChatGPT external-session handoff; no local model is called or relabeled.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 6. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.lock`, `self.model`, `self.receipts`, `self.roles`, `self.root`, `self.state`, `self.system`.

### Method `__init__`

```python
def __init__(self, root, roles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.root = Path(root).resolve()`
- `self.system = supervisor_brief(self.root)`
- `self.roles = set(roles)`
- Conditional branch: `not self.roles or not self.roles.issubset(ROLES)`.
- `self.model = 'ChatGPT (external session)'`
- `self.lock = threading.Lock()`
- `self.receipts = {}`
- `self.state = {'model': self.model, 'status': 'awaiting-assessment', 'last_action': None, 'summary': 'Awaiting a real ChatGPT external-session decision; no local model response is used.', 'finding': None, 'unknowns': ['No external ChatGPT assessment has been submitted.'], 'decisions': 0}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Explicit known active roles required')
```


#### Collaborators and side effects

`Path`, `Path(root).resolve`, `ValueError`, `self.roles.issubset`, `set`, `supervisor_brief`, `threading.Lock`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_check_context`

```python
def _check_context(self, context)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not isinstance(context, dict) or set(context.get('active_roles', [])) != self.roles`.
- `known = set(context.get('evidence_refs', []))`
- Conditional branch: `not all((isinstance(item, str) for item in known))`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Supervisor context does not match active roles')
raise ValueError('Evidence reference identifiers required')
```


#### Collaborators and side effects

`ValueError`, `all`, `context.get`, `isinstance`, `set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `assessment`

```python
def assessment(self, context)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self._check_context(context)`
- `from .external_supervisor import assessment_revision, build_assessment`
- Context-managed execution: `self.lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`assessment_revision`, `build_assessment`, `dict`, `self._check_context`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `assess`

```python
def assess(self, context)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.assessment(context)`
- Context-managed execution: `self.lock`.
- `return {'action': 'wait', 'summary': 'Awaiting ChatGPT external-session assessment.', 'finding': 'No external decision has been submitted for the current assessment.', 'evidence_refs': [], 'unknowns': ['A real external decision is required before supervised action.'], 'executable': False}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'action': 'wait', 'summary': 'Awaiting ChatGPT external-session assessment.', 'finding': 'No external decision has been submitted for the current assessment.', 'evidence_refs': [], 'unknowns': ['A real external decision is required before supervised action.'], 'executable': False}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.assessment`, `self.state.update`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `submit`

```python
def submit(self, context, body, dispatch)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self._check_context(context)`
- `from .external_supervisor import prepare_decision, request_fingerprint`
- `fingerprint = request_fingerprint(body)`
- `key = body['idempotency_key']`
- Context-managed execution: `self.lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(409, {'error': 'Idempotency key already identifies another request.'})
(200, dict(receipt['response'], idempotent_replay=True))
(status, prepared)
(200, response)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`dict`, `dispatch`, `isinstance`, `json.dumps`, `list`, `path.open`, `path.parent.mkdir`, `prepare_decision`, `prepared['decision'].get`, `request_fingerprint`, `self._check_context`, `self.receipts.get`, `self.state.update`, `stream.write`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `snapshot`

```python
def snapshot(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.lock`.
- `state['last_output'] = _latest_jsonl(self.root / 'data/development-agent/external-supervisor-decisions.jsonl')`
- `return state`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
state
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_latest_jsonl`, `dict`, `list`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ExternalSupervisor"]
  C --> M0["__init__"]
  C --> M1["_check_context"]
  C --> M2["assessment"]
  M2 --> M1
  C --> M3["assess"]
  M3 --> M2
  C --> M4["submit"]
  M4 --> M1
  C --> M5["snapshot"]
```

## ReasoningSupervisor

Defined at [onkorag\development\supervisor.py:212](C:/Users/radur/Desktop/onkorag/src/onkorag/development/supervisor.py:212).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 9. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.llm`, `self.lock`, `self.model`, `self.provider`, `self.roles`, `self.root`, `self.state`, `self.system`.

### Method `__init__`

```python
def __init__(self, root, llm, roles, model='configured-local-model')
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.root = Path(root).resolve()`
- `self.system = supervisor_brief(self.root)`
- `self.llm = llm`
- `self.roles = set(roles)`
- Conditional branch: `not self.roles or not self.roles.issubset(ROLES)`.
- `self.model = model`
- `self.provider = 'deepseek'`
- `self.lock = threading.Lock()`
- `self.state = {'model': model, 'status': 'not_run', 'last_action': None, 'summary': 'No supervisor assessment has run.', 'finding': None, 'unknowns': [], 'decisions': 0}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Explicit known active roles required')
```


#### Collaborators and side effects

`Path`, `Path(root).resolve`, `ValueError`, `self.roles.issubset`, `set`, `supervisor_brief`, `threading.Lock`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `from_config`

```python
def from_config(cls, root, config_path=None, roles=('variant_mapping', 'training_data', 'research'))
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from onkorag.core.config import Config`
- `from onkorag.privacy.egress import EgressPolicy`
- `from onkorag.rag.llm import OpenAICompatibleLLM`
- `path = Path(config_path) if config_path else Path(root) / 'config/local.toml'`
- `cfg = Config.load(path)`
- `llm = OpenAICompatibleLLM(cfg.llm.base_url, cfg.llm.model, EgressPolicy(cfg.privacy.egress_allowlist), temperature=0.0, timeout=min(cfg.llm.timeout, 120.0), api_key=cfg.llm.token(), min_interval_seconds=cfg.llm.min_interval_seconds, max_tokens=min(cfg.llm.max_tokens, 1024), chat_template_kwargs=cfg.llm.chat_template_kwargs)`
- `instance = cls(root, llm, roles, cfg.llm.model)`
- `instance.provider = 'local'`
- `return instance`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
instance
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Config.load`, `EgressPolicy`, `OpenAICompatibleLLM`, `Path`, `cfg.llm.token`, `cls`, `min`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `from_kimi_config`

```python
def from_kimi_config(cls, root, config_path=None, roles=('variant_mapping', 'training_data', 'research'))
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `import tomllib`
- `from onkorag.privacy.egress import EgressPolicy`
- `from onkorag.rag.llm import OpenAICompatibleLLM`
- `path = Path(config_path) if config_path else Path(root) / 'config/local.toml'`
- Context-managed execution: `path.open('rb')`.
- `key = data['kimi']['key']`
- `model = 'kimi-k3.1-pro-highspeed'`
- `llm = OpenAICompatibleLLM('https://api.moonshot.ai/v1', model, EgressPolicy(['api.moonshot.ai']), temperature=1.0, timeout=120.0, api_key=key, min_interval_seconds=3.1, max_tokens=2048)`
- `instance = cls(root, llm, roles, model)`
- `instance.provider = 'kimi'`
- `return instance`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
instance
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`EgressPolicy`, `OpenAICompatibleLLM`, `Path`, `cls`, `path.open`, `tomllib.load`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `from_deepseek_config`

```python
def from_deepseek_config(cls, root, config_path=None, roles=('variant_mapping', 'training_data', 'research'))
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .harness_config import resolve`
- `from onkorag.privacy.egress import EgressPolicy`
- `from onkorag.rag.llm import OpenAICompatibleLLM`
- `spec = resolve(root, config_path).orchestrator`
- `llm = OpenAICompatibleLLM(spec.base_url, spec.model, EgressPolicy([spec.host]), temperature=0.0, timeout=120.0, api_key=spec.api_key, min_interval_seconds=3.1, max_tokens=8192, reasoning_effort=spec.reasoning_effort or None)`
- `instance = cls(root, llm, roles, spec.model)`
- `instance.provider = spec.provider`
- `return instance`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
instance
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`EgressPolicy`, `OpenAICompatibleLLM`, `cls`, `resolve`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_audit`

```python
def _audit(self, kind, record)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `path = self.root / 'data/development-agent' / ('supervisor-' + kind + '.jsonl')`
- `path.parent.mkdir(parents=True, exist_ok=True)`
- Context-managed execution: `path.open('a', encoding='utf-8')`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`json.dumps`, `path.open`, `path.parent.mkdir`, `stream.write`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `assessment`

```python
def assessment(self, context)
```

Decorators: none.

Return the current snapshot with a fresh assessment revision; no model call.

#### Implementation behavior

- Conditional branch: `not isinstance(context, dict) or set(context.get('active_roles', [])) != self.roles`.
- `known = set(context.get('evidence_refs', []))`
- Conditional branch: `not all((isinstance(item, str) for item in known))`.
- `from .external_supervisor import assessment_revision, build_assessment`
- Context-managed execution: `self.lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

```python
raise ValueError('Supervisor context does not match active roles')
raise ValueError('Evidence reference identifiers required')
```


#### Collaborators and side effects

`ValueError`, `all`, `assessment_revision`, `build_assessment`, `context.get`, `dict`, `isinstance`, `set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `assess`

```python
def assess(self, context)
```

Decorators: none.

Return one validated decision; provider/schema failures always fail closed.

#### Implementation behavior

- Conditional branch: `not isinstance(context, dict) or set(context.get('active_roles', [])) != self.roles`.
- `known = set(context.get('evidence_refs', []))`
- Conditional branch: `not all((isinstance(item, str) for item in known))`.
- `bounded = {key: context[key] for key in ('active_roles', 'controller', 'tasks', 'subgoals', 'contracts', 'messages', 'evidence_refs') if key in context}`
- `user = '### AGGREGATE STATE\n' + json.dumps(bounded, ensure_ascii=False, sort_keys=True)`
- `prompt = {'at': time.time(), 'model': self.model, 'messages': [{'role': 'system', 'content': self.system}, {'role': 'user', 'content': user}]}`
- Context-managed execution: `self.lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

```python
raise ValueError('Supervisor context does not match active roles')
raise ValueError('Evidence reference identifiers required')
```


#### Collaborators and side effects

`ValueError`, `all`, `context.get`, `getattr`, `isinstance`, `json.dumps`, `print`, `self._audit`, `self._validate`, `self.llm.complete_json`, `self.state.update`, `set`, `time.time`, `token_budget.record`, `type`, `usage.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_validate`

```python
def _validate(self, raw, known)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return validate_supervisor_decision(raw, known, self.roles)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
validate_supervisor_decision(raw, known, self.roles)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`validate_supervisor_decision`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `snapshot`

```python
def snapshot(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.lock`.
- `state['last_output'] = _latest_jsonl(self.root / 'data/development-agent/supervisor-outputs.jsonl')`
- `state['last_prompt'] = _latest_jsonl(self.root / 'data/development-agent/supervisor-prompts.jsonl')`
- `return state`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
state
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_latest_jsonl`, `dict`, `list`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ReasoningSupervisor"]
  C --> M0["__init__"]
  C --> M1["from_config"]
  C --> M2["from_kimi_config"]
  C --> M3["from_deepseek_config"]
  C --> M4["_audit"]
  C --> M5["assessment"]
  C --> M6["assess"]
  M6 --> M4
  M6 --> M7
  C --> M7["_validate"]
  C --> M8["snapshot"]
```
