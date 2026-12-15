# onkorag\data\fixtures.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\data\fixtures.py](C:/Users/radur/Desktop/onkorag/src/onkorag/data/fixtures.py)
Source SHA-256: `f40e3b21e88ae90118e3c67e714d43551ce4f43ea0b122d015fa721c3c51b48e`

## Module documentation

SYNTHETIC data in MII-FHIR shape for offline development. No real patients. Not medical knowledge.

## NoisyMockLLM

Defined at [onkorag\data\fixtures.py:286](C:/Users/radur/Desktop/onkorag/src/onkorag/data/fixtures.py:286).

### Class documentation

Injects 0-2 unsupported claims per option at random, and remembers which were injected.

Inheritance: `MockLLM`.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.hallucinate`.

### Method `__init__`

```python
def __init__(self, seed: int=0, rate: float=0.5)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `super().__init__()`
- `self.rng, self.rate = (np.random.default_rng(seed), rate)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.random.default_rng`, `super`, `super().__init__`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_json`

```python
def complete_json(self, system, user)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.hallucinate = [h for h in HALLUCINATIONS if self.rng.random() < self.rate / len(HALLUCINATIONS) * 2]`
- `return super().complete_json(system, user)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
super().complete_json(system, user)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`, `self.rng.random`, `super`, `super().complete_json`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["NoisyMockLLM"]
  C --> M0["__init__"]
  C --> M1["complete_json"]
```
