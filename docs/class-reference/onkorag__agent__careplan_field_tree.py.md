# onkorag\agent\careplan_field_tree.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\agent\careplan_field_tree.py](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/careplan_field_tree.py)
Source SHA-256: `01a94807185d058ac923b98de4bf233b1e53834bcd7217b0e5a35734585af429`

## Module documentation

Parent-first field prompt tree for MII MTB CarePlan completion.

The model fills field values and evidence records; Python owns the FHIR resource
and its serialization. This module deliberately contains no full-resource prompt.

## FieldPrompt

Defined at [onkorag\agent\careplan_field_tree.py:15](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/careplan_field_tree.py:15).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
key: str
path: str
prompt: str
parent: str | None = None
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["FieldPrompt"]
```
