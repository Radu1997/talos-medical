# onkorag\public\mapping.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\public\mapping.py](C:/Users/radur/Desktop/onkorag/src/onkorag/public/mapping.py)
Source SHA-256: `075c167f1bd7a62e92832d14822c64a282af88fb0c529196af14c477ae0936f3`

## Module documentation

GDC case JSON (+ mutations, slides, cBioPortal MSI/TMB, CPTAC proteins) -> MII-shaped FHIR Bundle.

Times: GDC gives days relative to diagnosis. Absolute dates are a SYNTHETIC anchor
(1 July of year_of_diagnosis, else 2000); only differences between dates are meaningful.

Label: there is no tumour-board recommendation in TCGA/CPTAC. The label is the set of
first-line therapies actually RECEIVED within `window_days` of diagnosis. It is NOT written
into the Bundle as a Tumorkonferenz CarePlan, because no such board decision exists.

## Label

Defined at [onkorag\public\mapping.py:116](C:/Users/radur/Desktop/onkorag/src/onkorag/public/mapping.py:116).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
label: str | None
quality: str
n_treatments: int
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Label"]
```
