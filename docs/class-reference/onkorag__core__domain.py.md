# onkorag\core\domain.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\core\domain.py](C:/Users/radur/Desktop/onkorag/src/onkorag/core/domain.py)
Source SHA-256: `97c3ea0c52d70a9d4e46e37a13e87ac2e2f8a9310fa93586d7c003fbdc0e9df4`

## Module documentation

Internal, FHIR-independent case model. Only pseudonymised, minimised data lives here.

## Variant

Defined at [onkorag\core\domain.py:17](C:/Users/radur/Desktop/onkorag/src/onkorag/core/domain.py:17).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
gene: str
hgvs_c: str | None = None
hgvs_p: str | None = None
chrom: str | None = None
pos: int | None = None
ref: str | None = None
alt: str | None = None
vaf: float | None = None
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Variant"]
```

## ImagingRef

Defined at [onkorag\core\domain.py:29](C:/Users/radur/Desktop/onkorag/src/onkorag/core/domain.py:29).

### Class documentation

Pointer to pixel data (PACS / WSI archive). Pixels are never copied into the case.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
modality: str
description: str | None
series_uid: str | None
endpoint: str | None
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ImagingRef"]
```

## PatientCase

Defined at [onkorag\core\domain.py:38](C:/Users/radur/Desktop/onkorag/src/onkorag/core/domain.py:38).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
pseudonym: str
icd10: str | None = None
icdo3_topography: str | None = None
icdo3_morphology: str | None = None
t: str | None = None
n: str | None = None
m: str | None = None
uicc_stage: str | None = None
grading: str | None = None
age_at_dx: int | None = None
biomarkers: dict[str, str] = field(default_factory=dict)
variants: list[Variant] = field(default_factory=list)
prior_therapies: list[str] = field(default_factory=list)
patho_findings: dict[str, str] = field(default_factory=dict)
imaging: list[ImagingRef] = field(default_factory=list)
proteins: dict[str, float] = field(default_factory=dict)
measurements: dict[str, str] = field(default_factory=dict)
fhir_observations: list[dict[str, str]] = field(default_factory=list)
board_label: str | None = None
```


Instance attributes assigned directly in this class: none detected.

### Method `entity`

```python
def entity(self) -> str
```

Decorators: `property`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return (self.icd10 or 'UNK')[:3]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(self.icd10 or 'UNK')[:3]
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
  C["PatientCase"]
  C --> M0["entity"]
```
