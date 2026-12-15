# onkorag\agent\seeds.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\agent\seeds.py](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/seeds.py)
Source SHA-256: `3d50b8aad14acccfbe640eba17baa7996f2e22c7837db834c4a50ad6f5630871`

## Module documentation

Seed prompts per MII FHIR profile role.

For every resource whose profile maps to a role (fhir/profiles.py), the agent instantiates that
role's seed prompts. Seeds are the roots of the recursive prompt tree. The Tumorkonferenz CarePlan
is deliberately absent: it is the label and is stripped from the input before the agent sees it.

## SeedPrompt

Defined at [onkorag\agent\seeds.py:17](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/seeds.py:17).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
template: str
tool_hints: tuple[str, ...] = ()
priority: int = 1
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["SeedPrompt"]
```

## Task

Defined at [onkorag\agent\seeds.py:61](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/seeds.py:61).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
prompt: str
role: str
profile: str | None
hints: dict = field(default_factory=dict)
tool_hints: tuple[str, ...] = ()
priority: int = 1
```


Instance attributes assigned directly in this class: none detected.

### Method `key`

```python
def key(self) -> str
```

Decorators: `property`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return hashlib.sha1(' '.join(self.prompt.lower().split()).encode()).hexdigest()[:12]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
hashlib.sha1(' '.join(self.prompt.lower().split()).encode()).hexdigest()[:12]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`' '.join`, `' '.join(self.prompt.lower().split()).encode`, `hashlib.sha1`, `hashlib.sha1(' '.join(self.prompt.lower().split()).encode()).hexdigest`, `self.prompt.lower`, `self.prompt.lower().split`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Task"]
  C --> M0["key"]
```

## _Safe

Defined at [onkorag\agent\seeds.py:74](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/seeds.py:74).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `dict`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__missing__`

```python
def __missing__(self, k)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return 'unknown'`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
'unknown'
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
  C["_Safe"]
  C --> M0["__missing__"]
```
