# onkorag\research\inference_checkpoint.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\inference_checkpoint.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/inference_checkpoint.py)
Source SHA-256: `f9d7fdced99c7f65ae63b6d1bee404d23d621926a9991449342f6c9e3ca82fe8`

## Module documentation

Atomic, exact-request checkpoints for deterministic cohort inference.

## CheckpointedLLM

Defined at [onkorag\research\inference_checkpoint.py:9](C:/Users/radur/Desktop/onkorag/src/onkorag/research/inference_checkpoint.py:9).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.directory`, `self.identity`, `self.llm`.

### Method `__init__`

```python
def __init__(self, llm, directory, identity)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.llm = llm`
- `self.directory = Path(directory)`
- `self.directory.mkdir(parents=True, exist_ok=True)`
- `self.identity = identity`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `self.directory.mkdir`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_json`

```python
def complete_json(self, system, user)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `key = hashlib.sha256(json.dumps([self.identity, system, user], ensure_ascii=False, sort_keys=True).encode()).hexdigest()`
- `path = self.directory / (key + '.json')`
- Conditional branch: `path.exists()`.
- `response = self.llm.complete_json(system, user)`
- Conditional branch: `not isinstance(response, dict)`.
- Conditional branch: `response.get('generation_error')`.
- `write_json(path, {'request_sha256': key, 'response': response})`
- `return response`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
saved['response']
response
```


Explicitly raised exceptions:

```python
raise ValueError('Cannot checkpoint a non-object response')
```


#### Collaborators and side effects

`ValueError`, `hashlib.sha256`, `hashlib.sha256(json.dumps([self.identity, system, user], ensure_ascii=False, sort_keys=True).encode()).hexdigest`, `isinstance`, `json.dumps`, `json.dumps([self.identity, system, user], ensure_ascii=False, sort_keys=True).encode`, `json.loads`, `path.exists`, `path.read_text`, `response.get`, `saved.get`, `saved['response'].get`, `self.llm.complete_json`, `write_json`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_text`

```python
def complete_text(self, system, user)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `key = hashlib.sha256(json.dumps([self.identity, 'plain-text-v1', system, user], ensure_ascii=False, sort_keys=True).encode()).hexdigest()`
- `path = self.directory / (key + '.json')`
- Conditional branch: `path.exists()`.
- `response = self.llm.complete_text(system, user)`
- Conditional branch: `not isinstance(response, str) or not response.strip()`.
- Conditional branch: `not response.startswith('UNRESOLVED: Provider')`.
- `return response`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
saved['response']
response
```


Explicitly raised exceptions:

```python
raise ValueError('Cannot checkpoint empty text')
```


#### Collaborators and side effects

`ValueError`, `hashlib.sha256`, `hashlib.sha256(json.dumps([self.identity, 'plain-text-v1', system, user], ensure_ascii=False, sort_keys=True).encode()).hexdigest`, `isinstance`, `json.dumps`, `json.dumps([self.identity, 'plain-text-v1', system, user], ensure_ascii=False, sort_keys=True).encode`, `json.loads`, `path.exists`, `path.read_text`, `response.startswith`, `response.strip`, `saved.get`, `self.llm.complete_text`, `write_json`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CheckpointedLLM"]
  C --> M0["__init__"]
  C --> M1["complete_json"]
  C --> M2["complete_text"]
```
