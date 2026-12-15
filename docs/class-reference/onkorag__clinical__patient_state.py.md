# onkorag\clinical\patient_state.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\clinical\patient_state.py](C:/Users/radur/Desktop/onkorag/src/onkorag/clinical/patient_state.py)
Source SHA-256: `40c111b5627c82f429d350bbe60909cbddb12b93a370b45734e2825dfbe02719`

## Module documentation

Identity-minimised patient-state extraction from FHIR R4 bundles.

Values retain resource provenance and time. Missing, explicit negative, stale, and
contradictory findings remain distinct; this module does not resolve conflicts.

## PatientFact

Defined at [onkorag\clinical\patient_state.py:18](C:/Users/radur/Desktop/onkorag/src/onkorag/clinical/patient_state.py:18).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
field: str
value: str | int | float | bool | None
status: str
resource_type: str | None = None
resource_id: str | None = None
code: str | None = None
effective_date: str | None = None
recorded_date: str | None = None
unit: str | None = None
stale: bool = False
conflict: bool = False
provenance: str = 'FHIR'
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PatientFact"]
```

## PatientState

Defined at [onkorag\clinical\patient_state.py:34](C:/Users/radur/Desktop/onkorag/src/onkorag/clinical/patient_state.py:34).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
decision_date: str
facts: list[PatientFact] = field(default_factory=list)
flags: list[dict] = field(default_factory=list)
```


Instance attributes assigned directly in this class: none detected.

### Method `values`

```python
def values(self, field_name: str) -> list[PatientFact]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return [fact for fact in self.facts if fact.field == field_name]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
[fact for fact in self.facts if fact.field == field_name]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `to_dict`

```python
def to_dict(self) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return {'decision_date': self.decision_date, 'facts': [asdict(fact) for fact in self.facts], 'flags': self.flags}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'decision_date': self.decision_date, 'facts': [asdict(fact) for fact in self.facts], 'flags': self.flags}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`asdict`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PatientState"]
  C --> M0["values"]
  C --> M1["to_dict"]
```
