# onkorag\development\compiler.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\compiler.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/compiler.py)
Source SHA-256: `edaf7dde6c62f26766eac9d0c818f1ab325ea3f61d1d04ae2b474a0b61fde1bb`

## Module documentation

Compile orchestrator-approved subgoals into implementation contracts.

Provider is resolved per call from the harness configuration (default DeepSeek).
A single flip in ``config/local.toml`` ``[harness.models] preset`` (or the
``ONKORAG_HARNESS_PRESET`` environment variable) switches the compiler back to
Kimi via the ``legacy`` preset. The contract never contains implementation source.

## DelegationError

Defined at [onkorag\development\compiler.py:59](C:/Users/radur/Desktop/onkorag/src/onkorag/development/compiler.py:59).

### Class documentation

Bounded, sanitized structured failure for a delegation stage.

Inheritance: `RuntimeError`.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.error_type`, `self.finish_reason`, `self.provider`, `self.retryable`, `self.stage`.

### Method `__init__`

```python
def __init__(self, stage: str, error_type: str, provider: str | None=None, finish_reason: str | None=None, retryable: bool=False) -> None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.stage = normalize_stage(stage)`
- `self.error_type = normalize_error_type(error_type)`
- `self.provider = normalize_provider(provider)`
- `self.finish_reason = normalize_finish_reason(finish_reason)`
- `self.retryable = bool(retryable)`
- `super().__init__(self.stage + ':' + self.error_type)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`bool`, `normalize_error_type`, `normalize_finish_reason`, `normalize_provider`, `normalize_stage`, `super`, `super().__init__`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `as_dict`

```python
def as_dict(self) -> dict[str, Any]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return {'stage': self.stage, 'error_type': self.error_type, 'provider': self.provider, 'finish_reason': self.finish_reason, 'retryable': self.retryable}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'stage': self.stage, 'error_type': self.error_type, 'provider': self.provider, 'finish_reason': self.finish_reason, 'retryable': self.retryable}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["DelegationError"]
  C --> M0["__init__"]
  C --> M1["as_dict"]
```
