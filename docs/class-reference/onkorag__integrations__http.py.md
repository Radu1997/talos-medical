# onkorag\integrations\http.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\integrations\http.py](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/http.py)
Source SHA-256: `7553bd78040bfcc0fea7432565ce82b657d0ea3b038d1e6daecfbec1c8b2d332`

## Module documentation

Authenticated JSON transport shared by inference providers. No response bodies in errors.

## ProviderError

Defined at [onkorag\integrations\http.py:12](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/http.py:12).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `RuntimeError`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, message, *, status=None, retry_after=None, code=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `super().__init__(message)`
- `self.status, self.retry_after, self.code = (status, retry_after, code)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`super`, `super().__init__`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ProviderError"]
  C --> M0["__init__"]
```
