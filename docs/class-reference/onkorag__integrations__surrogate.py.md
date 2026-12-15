# onkorag\integrations\surrogate.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\integrations\surrogate.py](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/surrogate.py)
Source SHA-256: `4efab530258e56648165379d76b0d04bc3bb5a41bdb73e3c91d741c085594057`

## Module documentation

Multi-task surrogate over physics labels with MC-dropout uncertainty.

The surrogate predicts affinity, barrier and efficiency from a feature vector.
It is a small MLP, not a graph network, but the interface is the one a GNN would
expose: fit on rows, predict mean and uncertainty per task.

## MultiTaskSurrogate

Defined at [onkorag\integrations\surrogate.py:15](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/surrogate.py:15).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `nn.Module`.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.heads`, `self.trunk`.

### Method `__init__`

```python
def __init__(self, input_dim, hidden=32, dropout=0.1)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `super().__init__()`
- `self.trunk = nn.Sequential(nn.Linear(input_dim, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, hidden), nn.ReLU())`
- `self.heads = nn.ModuleDict({name: nn.Linear(hidden, 1) for name in TASKS})`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`nn.Dropout`, `nn.Linear`, `nn.ModuleDict`, `nn.ReLU`, `nn.Sequential`, `super`, `super().__init__`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `forward`

```python
def forward(self, features)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `hidden = self.trunk(features)`
- `return {name: head(hidden).squeeze(-1) for name, head in self.heads.items()}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{name: head(hidden).squeeze(-1) for name, head in self.heads.items()}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`head`, `head(hidden).squeeze`, `self.heads.items`, `self.trunk`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["MultiTaskSurrogate"]
  C --> M0["__init__"]
  C --> M1["forward"]
```
