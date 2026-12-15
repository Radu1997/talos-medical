# onkorag\research\studies.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\studies.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/studies.py)
Source SHA-256: `e9fbc24ce9c71a388033c9d630e9b565f716ed9af28132bbcfbacbb3c946400a`

## Module documentation

DSF-ready study proposals and verified study-result citation contracts.

Preparing a proposal is local. Submission requires a configured institutional endpoint,
approved protocol and consent/ethics metadata. Patient-level identifiers are rejected.

## StudyHypothesis

Defined at [onkorag\research\studies.py:16](C:/Users/radur/Desktop/onkorag/src/onkorag/research/studies.py:16).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
id: str
question: str
rationale: str
population: dict[str, Any]
exposure: str
comparator: str
outcomes: list[str]
analysis_plan: str
evidence_ids: list[str] = field(default_factory=list)
exploratory: bool = True
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["StudyHypothesis"]
```

## StudyProtocol

Defined at [onkorag\research\studies.py:30](C:/Users/radur/Desktop/onkorag/src/onkorag/research/studies.py:30).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
protocol_id: str
title: str
hypotheses: list[StudyHypothesis]
dataset_hash: str
cohort_definition: dict[str, Any]
inclusion_criteria: list[str]
exclusion_criteria: list[str]
privacy: dict[str, Any]
ethics_approval_id: str | None = None
dsf_project_id: str | None = None
```


Instance attributes assigned directly in this class: none detected.

### Method `to_dict`

```python
def to_dict(self) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return asdict(self)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
asdict(self)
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
  C["StudyProtocol"]
  C --> M0["to_dict"]
```
