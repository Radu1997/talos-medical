# onkorag\privacy\audit.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\privacy\audit.py](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/audit.py)
Source SHA-256: `ff0c270a19a66c4f18f8a1ef6406ee7ab02cc1fcad3b39a6b9e9ccfe075e670a`

## Module documentation

Append-only JSONL audit trail (GDPR Art. 5(2) accountability, AI Act Art. 12 logging).

## AuditLog

Defined at [onkorag\privacy\audit.py:10](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/audit.py:10).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.path`.

### Method `__init__`

```python
def __init__(self, path: str | Path)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.path = Path(path)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `write`

```python
def write(self, action: str, pseudonym: str, payload: object, **meta) -> None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `digest = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()`
- `rec = {'ts': time.time(), 'action': action, 'pseudonym': pseudonym, 'payload_sha256': digest, **meta}`
- Context-managed execution: `self.path.open('a')`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`f.write`, `hashlib.sha256`, `hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest`, `json.dumps`, `json.dumps(payload, sort_keys=True, default=str).encode`, `self.path.open`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["AuditLog"]
  C --> M0["__init__"]
  C --> M1["write"]
```
