# onkorag\toxicity\faers.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\toxicity\faers.py](C:/Users/radur/Desktop/onkorag/src/onkorag/toxicity/faers.py)
Source SHA-256: `db3aca4ea1a41a69836f699284ef1fdf22b335eaadbfdca79ca02a67315d725a`

## Module documentation

Crawl FDA FAERS via openFDA and keep oncology-indication case reports.

## ToxicityReport

Defined at [onkorag\toxicity\faers.py:15](C:/Users/radur/Desktop/onkorag/src/onkorag/toxicity/faers.py:15).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
report_id: str
received_date: str
serious: bool
age_years: float | None
sex: str
drug: str
indication: str
reactions: list = field(default_factory=list)
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ToxicityReport"]
```
