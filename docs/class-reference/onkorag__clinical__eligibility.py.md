# onkorag\clinical\eligibility.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\clinical\eligibility.py](C:/Users/radur/Desktop/onkorag/src/onkorag/clinical/eligibility.py)
Source SHA-256: `05cdfc070a640d5cf6c328aea75b7ce4758423525e2c50d862fce004ecfe18ac`

## Module documentation

Conservative, citation-traceable therapy eligibility and ranking.

Only structured evidence is evaluated. Free-text impressions are never converted into
eligibility criteria, and a medication/dose is reported only when explicitly sourced.

## Criterion

Defined at [onkorag\clinical\eligibility.py:15](C:/Users/radur/Desktop/onkorag/src/onkorag/clinical/eligibility.py:15).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
id: str
field: str
operator: str
value: Any
polarity: str
source_id: str
exact_passage: str
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Criterion"]
```

## RegimenDetails

Defined at [onkorag\clinical\eligibility.py:26](C:/Users/radur/Desktop/onkorag/src/onkorag/clinical/eligibility.py:26).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
drug: str | None = None
dose: str | None = None
route: str | None = None
schedule: str | None = None
duration: str | None = None
source_id: str | None = None
exact_passage: str | None = None
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RegimenDetails"]
```

## CriterionResult

Defined at [onkorag\clinical\eligibility.py:37](C:/Users/radur/Desktop/onkorag/src/onkorag/clinical/eligibility.py:37).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
criterion: dict
status: str
patient_facts: list[dict] = field(default_factory=list)
reason: str = ''
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CriterionResult"]
```
