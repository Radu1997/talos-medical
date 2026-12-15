# onkorag\privacy\egress.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\privacy\egress.py](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/egress.py)
Source SHA-256: `2b0a5c5533767ed47c5dfd3872ff41efa402729ad564ade84f31ed415a34a8f8`

## Module documentation

Hard block on sending patient-derived data to non-allow-listed hosts (GDPR Art. 5(1)(f), 32).

## EgressBlocked

Defined at [onkorag\privacy\egress.py:7](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/egress.py:7).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `RuntimeError`.
Decorators: none.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["EgressBlocked"]
```

## EgressPolicy

Defined at [onkorag\privacy\egress.py:11](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/egress.py:11).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.allow`.

### Method `__init__`

```python
def __init__(self, allowlist: list[str])
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.allow = {h.lower() for h in allowlist}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`h.lower`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `check`

```python
def check(self, url: str) -> None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `host = (urlparse(url).hostname or '').lower()`
- Conditional branch: `host not in self.allow`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise EgressBlocked(f"host '{host}' not in egress allowlist")
```


#### Collaborators and side effects

`(urlparse(url).hostname or '').lower`, `EgressBlocked`, `urlparse`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["EgressPolicy"]
  C --> M0["__init__"]
  C --> M1["check"]
```
