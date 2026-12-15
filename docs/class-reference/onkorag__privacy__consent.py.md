# onkorag\privacy\consent.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\privacy\consent.py](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/consent.py)
Source SHA-256: `fb95179a35859da8a8a72425285cec649fecaddfed8cfe9a6d5bee2148c3b6fd`

## Module documentation

MII broad-consent gate for SECONDARY use (training, calibration, similar-case retrieval).

Primary use (decision support for the patient's own treatment) has a different legal basis
(GDPR Art. 9(2)(h) + national/Land hospital law) and is NOT decided by this gate.
Deny by default.

## ConsentGate

Defined at [onkorag\privacy\consent.py:12](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/consent.py:12).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.required`, `self.system`.

### Method `__init__`

```python
def __init__(self, system: str, required_codes: list[str])
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.system = system`
- `self.required = set(required_codes)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_permitted_codes`

```python
def _permitted_codes(self, consent: dict, today: date) -> set[str]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `consent.get('status') != 'active'`.
- `out: set[str] = set()`
- `top = consent.get('provision', {})`
- Iteration: `prov` over `top.get('provision', []) + [top]`.
- `return out`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
set()
out
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`c.get`, `cc.get`, `consent.get`, `date.fromisoformat`, `out.add`, `period.get`, `prov.get`, `set`, `top.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `allows_secondary_use`

```python
def allows_secondary_use(self, consents: list[dict], today: date | None=None) -> bool
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `today = today or date.today()`
- `granted: set[str] = set()`
- Iteration: `c` over `consents`.
- `return self.required <= granted`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.required <= granted
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`date.today`, `self._permitted_codes`, `set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ConsentGate"]
  C --> M0["__init__"]
  C --> M1["_permitted_codes"]
  C --> M2["allows_secondary_use"]
  M2 --> M1
```
