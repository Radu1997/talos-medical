# onkorag\workflows\cellgemma_replay.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\workflows\cellgemma_replay.py](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/cellgemma_replay.py)
Source SHA-256: `0ee2930ec9ca482b496d048f05d903e6ac40eae046814a2ac8a7ee6a1b3af3cd`

## Module documentation

Replay the released CellGemma Tahoe control and intervention example entirely offline.

## replay.<locals>.ProgressLogitsProcessor

Defined at [onkorag\workflows\cellgemma_replay.py:238](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/cellgemma_replay.py:238).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `transformers.LogitsProcessor`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__call__`

```python
def __call__(self, input_ids, scores)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `step = int(input_ids.shape[1] - inputs['input_ids'].shape[1])`
- Conditional branch: `step % 256 == 0`.
- `return scores`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
scores
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(row > row[token]).sum`, `diagnostic_path.open`, `float`, `int`, `json.dumps`, `print`, `scores[0].detach`, `scores[0].detach().float`, `stream.write`, `torch.logsumexp`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["replay.<locals>.ProgressLogitsProcessor"]
  C --> M0["__call__"]
```
