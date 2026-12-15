# onkorag\training\field_scores.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\training\field_scores.py](C:/Users/radur/Desktop/onkorag/src/onkorag/training/field_scores.py)
Source SHA-256: `2d703f7d98dc046ce1014b10f3032c9e5995f037ed23858518b95011436412e2`

## Module documentation

Deterministic typed comparisons and evidence checks; no network calls during loss computation.

Terminology aliases and source snapshots are evaluator-owned, never model-authored.
Unknown concepts/units are not converted by a language model.

## Resources

Defined at [onkorag\training\field_scores.py:262](C:/Users/radur/Desktop/onkorag/src/onkorag/training/field_scores.py:262).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.global_`, `self.local`.

### Method `__init__`

```python
def __init__(self, plan, bundle=None, external=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.local = {}`
- `self.global_ = dict(external or {})`
- Iteration: `r` over `plan.get('contained', [])`.
- Iteration: `entry` over `(bundle or {}).get('entry', [])`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(bundle or {}).get`, `dict`, `entry.get`, `filter`, `plan.get`, `r.get`, `str`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `resolve`

```python
def resolve(self, ref)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return (self.local if str(ref).startswith('#') else self.global_).get(ref)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(self.local if str(ref).startswith('#') else self.global_).get(ref)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(self.local if str(ref).startswith('#') else self.global_).get`, `str`, `str(ref).startswith`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Resources"]
  C --> M0["__init__"]
  C --> M1["resolve"]
```
