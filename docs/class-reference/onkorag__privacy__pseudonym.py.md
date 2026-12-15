# onkorag\privacy\pseudonym.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\privacy\pseudonym.py](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/pseudonym.py)
Source SHA-256: `b04687fd0fa550f8adebd9c96d6c594dc279eba1e8c2f2b569b131e760c1592f`

## Module documentation

Keyed pseudonymisation. NOTE: pseudonymised data is still personal data (GDPR Recital 26).

## Pseudonymizer

Defined at [onkorag\privacy\pseudonym.py:9](C:/Users/radur/Desktop/onkorag/src/onkorag/privacy/pseudonym.py:9).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.key`.

### Method `__init__`

```python
def __init__(self, key: bytes)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `len(key) < 32`.
- `self.key = key`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('pseudonymisation key must be >= 32 bytes')
```


#### Collaborators and side effects

`ValueError`, `len`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `from_env`

```python
def from_env(cls, var: str) -> 'Pseudonymizer'
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `val = os.environ.get(var)`
- Conditional branch: `not val`.
- `return cls(val.encode())`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
cls(val.encode())
```


Explicitly raised exceptions:

```python
raise RuntimeError(f'set {var} (>=32 bytes, kept outside the repo, e.g. in a secrets store)')
```


#### Collaborators and side effects

`RuntimeError`, `cls`, `os.environ.get`, `val.encode`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `__call__`

```python
def __call__(self, patient_id: str) -> str
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return hmac.new(self.key, patient_id.encode(), hashlib.sha256).hexdigest()[:20]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
hmac.new(self.key, patient_id.encode(), hashlib.sha256).hexdigest()[:20]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`hmac.new`, `hmac.new(self.key, patient_id.encode(), hashlib.sha256).hexdigest`, `patient_id.encode`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Pseudonymizer"]
  C --> M0["__init__"]
  C --> M1["from_env"]
  C --> M2["__call__"]
```
