# onkorag\research\longitudinal_context.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\longitudinal_context.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/longitudinal_context.py)
Source SHA-256: `c193786643aec80de703f27369d1139d69bbc5106f59131dac7e6c171ad65304`

## Module documentation

Past-only clinical history with lossless factoring of repeated observations.

## LongitudinalContext

Defined at [onkorag\research\longitudinal_context.py:7](C:/Users/radur/Desktop/onkorag/src/onkorag/research/longitudinal_context.py:7).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.events`, `self.history`, `self.last_date`, `self.parent`.

### Method `__init__`

```python
def __init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.parent = None`
- `self.history = None`
- `self.last_date = None`
- `self.events = []`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `add`

```python
def add(self, row)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `parent = row['provenance'].get('parent_case_id', row['provenance']['case_id'])`
- `date = row.get('longitudinal_generation', {}).get('decision_date')`
- Conditional branch: `parent != self.parent`.
- Conditional branch: `self.last_date and date and (date < self.last_date)`.
- `self.last_date = date`
- `current = clinical_input(row['bundle'])`
- Iteration: `condition` over `current['conditions']`.
- Iteration: `(name, items)` over `current['longitudinal_observations'].items()`.
- Iteration: `e` over `row['bundle']['entry']`.
- `return {'through': date, 'observations': compact_history(self.history), 'documented_treatment_events': deepcopy(self.events), 'interpretation': 'Past and current findings only. Undated values have unknown availability. Proposed CarePlans are not administered treatments. No observed treatment history is not proof of no prior treatment.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'through': date, 'observations': compact_history(self.history), 'documented_treatment_events': deepcopy(self.events), 'interpretation': 'Past and current findings only. Undated values have unknown availability. Proposed CarePlans are not administered treatments. No observed treatment history is not proof of no prior treatment.'}
```


Explicitly raised exceptions:

```python
raise ValueError('Nonchronological patient input')
raise ValueError('Future observation in therapy input')
```


#### Collaborators and side effects

`ValueError`, `clinical_input`, `compact_history`, `current['longitudinal_observations'].items`, `deepcopy`, `r.get`, `row.get`, `row.get('longitudinal_generation', {}).get`, `row['provenance'].get`, `saved.append`, `self.events.append`, `self.history['conditions'].append`, `self.history['longitudinal_observations'].setdefault`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["LongitudinalContext"]
  C --> M0["__init__"]
  C --> M1["add"]
```
