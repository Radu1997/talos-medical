# onkorag\labs\model.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\labs\model.py](C:/Users/radur/Desktop/onkorag/src/onkorag/labs/model.py)
Source SHA-256: `35c9558e7de5b5073b6b79537c90b0eb702c2b1f62d9eca4b4a4e65acc3fc995`

## Module documentation

Normalized lab value model shared by every source adapter.

## LabValue

Defined at [onkorag\labs\model.py:9](C:/Users/radur/Desktop/onkorag/src/onkorag/labs/model.py:9).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
subject_id: str
code: str
display: str
value: float
unit: str
effective_datetime: str = ''
reference_low: float | None = None
reference_high: float | None = None
source: str = ''
specimen: str = 'blood'
status: str = 'final'
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["LabValue"]
```
