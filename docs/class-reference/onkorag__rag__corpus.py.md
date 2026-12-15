# onkorag\rag\corpus.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\rag\corpus.py](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/corpus.py)
Source SHA-256: `7e055b88b67cd990abd0e10d19fe055a62f9d7fb0e1fec9e8b144080cf3f5756`

## Module documentation

Knowledge corpus: guidelines (e.g. S3-Leitlinien), evidence DBs (CIViC), trial registries.

Deliberately contains NO patient records: retrieving other patients' cases into a prompt is a
disclosure of their health data and a membership-inference surface.

## Chunk

Defined at [onkorag\rag\corpus.py:14](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/corpus.py:14).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
id: str
source: str
text: str
entity: str = '*'
therapy_codes: tuple[str, ...] = field(default_factory=tuple)
evidence_level: str | None = None
source_type: str = 'literature'
publication_date: str | None = None
histology: tuple[str, ...] = field(default_factory=tuple)
stages: tuple[str, ...] = field(default_factory=tuple)
biomarkers: tuple[str, ...] = field(default_factory=tuple)
population_match: str = 'unknown'
evidence_quality: str | None = None
treatment_line: str | None = None
required_criteria: tuple[dict, ...] = field(default_factory=tuple)
exclusionary_criteria: tuple[dict, ...] = field(default_factory=tuple)
regimen: dict | None = None
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Chunk"]
```
