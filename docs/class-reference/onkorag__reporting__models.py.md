# onkorag\reporting\models.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\reporting\models.py](C:/Users/radur/Desktop/onkorag/src/onkorag/reporting/models.py)
Source SHA-256: `4495dba33da8ce7eba0bb23f33902f76df8619c599d690610e9264d49de5d2a7`

## Module documentation

Report object and a FHIR CarePlan *draft* (status=draft, intent=proposal) for the tumour board UI.

## KeptClaim

Defined at [onkorag\reporting\models.py:11](C:/Users/radur/Desktop/onkorag/src/onkorag/reporting/models.py:11).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
therapy: str
text: str
citations: list[str]
support: float
evidence: list[dict] = field(default_factory=list)
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["KeptClaim"]
```

## Report

Defined at [onkorag\reporting\models.py:20](C:/Users/radur/Desktop/onkorag/src/onkorag/reporting/models.py:20).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
pseudonym: str
entity: str
status: str
defer_reason: str | None
alpha_treatment: float
prediction_set: list[str]
probabilities: dict[str, float]
group_conditional: bool
alpha_claims: float
claim_threshold: float
claims: list[KeptClaim] = field(default_factory=list)
claims_dropped: int = 0
research_hypotheses: list[str] = field(default_factory=list)
model_version: str = '0.1.0'
disclaimer: str = DISCLAIMER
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
  C["Report"]
  C --> M0["to_dict"]
```
