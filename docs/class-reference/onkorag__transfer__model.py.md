# onkorag\transfer\model.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\transfer\model.py](C:/Users/radur/Desktop/onkorag/src/onkorag/transfer/model.py)
Source SHA-256: `6ab3e7f33fee5ffcc6889e8ce02757dcce675e98cb20d9df7cb46960f4c70956`

## Module documentation

Multi-task model: expression perturbation + numerical toxicity endpoint.

## PhysicsCellModel

Defined at [onkorag\transfer\model.py:8](C:/Users/radur/Desktop/onkorag/src/onkorag/transfer/model.py:8).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `nn.Module`.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.encoder`, `self.expression_head`, `self.toxicity_head`.

### Method `__init__`

```python
def __init__(self, expression_dim, drug_dim=4, hidden=64)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `super().__init__()`
- Conditional branch: `expression_dim < 2`.
- `self.encoder = nn.Sequential(nn.Linear(expression_dim + drug_dim, hidden), nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU())`
- `self.expression_head = nn.Linear(hidden, expression_dim)`
- `self.toxicity_head = nn.Linear(hidden, 1)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('expression_dim must be at least 2')
```


#### Collaborators and side effects

`ValueError`, `nn.Linear`, `nn.ReLU`, `nn.Sequential`, `super`, `super().__init__`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `forward`

```python
def forward(self, expression, drug)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `expression.dim() != 2 or drug.dim() != 2`.
- Conditional branch: `expression.shape[0] != drug.shape[0]`.
- `latent = self.encoder(torch.cat([expression, drug], dim=1))`
- `return {'expression_delta': self.expression_head(latent), 'toxicity_logit': self.toxicity_head(latent).squeeze(-1), 'latent': latent}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'expression_delta': self.expression_head(latent), 'toxicity_logit': self.toxicity_head(latent).squeeze(-1), 'latent': latent}
```


Explicitly raised exceptions:

```python
raise ValueError('expression and drug must be 2-D tensors')
raise ValueError('expression and drug batch sizes differ')
```


#### Collaborators and side effects

`ValueError`, `drug.dim`, `expression.dim`, `self.encoder`, `self.expression_head`, `self.toxicity_head`, `self.toxicity_head(latent).squeeze`, `torch.cat`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PhysicsCellModel"]
  C --> M0["__init__"]
  C --> M1["forward"]
```
