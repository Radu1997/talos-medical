# onkorag\data\spatial_mri\contract.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\data\spatial_mri\contract.py](C:/Users/radur/Desktop/onkorag/src/onkorag/data/spatial_mri/contract.py)
Source SHA-256: `287491200c7af7e0500606c3a064b82c9f2e0f8423c50c46aa85c4f9517ca13a`

## Module documentation

Fail-closed data, provenance and immutability contracts for spatial MRI.

The validators in this module establish software eligibility only. They cannot
prove biological identity, assay quality or registration accuracy.

## ContractError

Defined at [onkorag\data\spatial_mri\contract.py:19](C:/Users/radur/Desktop/onkorag/src/onkorag/data/spatial_mri/contract.py:19).

### Class documentation

A machine-readable contract rejection.

Inheritance: `ValueError`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.reason`.

### Method `__init__`

```python
def __init__(self, reason: str, detail: str | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.reason = str(reason)`
- `super().__init__(self.reason if detail is None else f'{self.reason}: {detail}')`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`str`, `super`, `super().__init__`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ContractError"]
  C --> M0["__init__"]
```
