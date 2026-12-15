# onkorag\learning\adversarial.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\learning\adversarial.py](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/adversarial.py)
Source SHA-256: `2b670a698a292f543aeb34abd89d4a03681811645c4dbb3281b2dc6cba43c9ce`

## Module documentation

Constrained discrete conditional GAN and evidence-grounded pair critic.

GAN realism and model opinions are not clinical validity probabilities.

## ConditionalGAN

Defined at [onkorag\learning\adversarial.py:35](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/adversarial.py:35).

### Class documentation

Straight-through Gumbel generator selects permitted whole-record transformations.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.discriminator`, `self.dopt`, `self.generator`, `self.gopt`, `self.history`.

### Method `__init__`

```python
def __init__(self, actions, condition_dim, seed=20261014)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `torch.manual_seed(seed)`
- `torch.set_num_threads(2)`
- `self.generator = nn.Sequential(nn.Linear(condition_dim + 16, 64), nn.LeakyReLU(0.2), nn.Linear(64, actions))`
- `self.discriminator = nn.Sequential(nn.Linear(DIM + condition_dim, 64), nn.LeakyReLU(0.2), nn.Linear(64, 1))`
- `self.gopt = torch.optim.Adam(self.generator.parameters(), lr=0.001, betas=(0.5, 0.999))`
- `self.dopt = torch.optim.Adam(self.discriminator.parameters(), lr=0.001, betas=(0.5, 0.999))`
- `self.history = []`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`nn.LeakyReLU`, `nn.Linear`, `nn.Sequential`, `self.discriminator.parameters`, `self.generator.parameters`, `torch.manual_seed`, `torch.optim.Adam`, `torch.set_num_threads`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fit`

```python
def fit(self, candidates, conditions, steps=100)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `x, c = (torch.tensor(candidates), torch.tensor(conditions))`
- Iteration: `step` over `range(steps)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(probs * probs.clamp_min(1e-08).log()).sum`, `(probs * probs.clamp_min(1e-08).log()).sum(1).mean`, `(weights[:, :, None] * x).sum`, `F.binary_cross_entropy_with_logits`, `F.gumbel_softmax`, `entropy.detach`, `fake.detach`, `float`, `len`, `logits.softmax`, `loss_d.backward`, `loss_d.detach`, `loss_g.backward`, `loss_g.detach`, `p.requires_grad_`, `probs.clamp_min`, `probs.clamp_min(1e-08).log`, `range`, `self.discriminator`, `self.discriminator.parameters`, `self.dopt.step`, `self.dopt.zero_grad`, `self.generator`, `self.gopt.step`, `self.gopt.zero_grad`, `self.history.append`, `torch.cat`, `torch.ones`, `torch.randn`, `torch.tensor`, `torch.zeros`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `propose`

```python
def propose(self, conditions)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `torch.no_grad()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
torch.multinomial(p, 1).flatten().tolist()
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`, `self.generator`, `self.generator(torch.cat([c, torch.randn(len(c), 16)], 1)).softmax`, `torch.cat`, `torch.multinomial`, `torch.multinomial(p, 1).flatten`, `torch.multinomial(p, 1).flatten().tolist`, `torch.no_grad`, `torch.randn`, `torch.tensor`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `score`

```python
def score(self, features, condition)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `torch.no_grad()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
float(self.discriminator(torch.tensor([list(features) + list(condition)])).sigmoid()[0, 0])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`float`, `list`, `self.discriminator`, `self.discriminator(torch.tensor([list(features) + list(condition)])).sigmoid`, `torch.no_grad`, `torch.tensor`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `feedback`

```python
def feedback(self, features, condition, accepted)
```

Decorators: none.

Auxiliary critic update from reasoning checks; model labels remain weak labels.

#### Implementation behavior

- `self.dopt.zero_grad()`
- `z = torch.tensor([list(features) + list(condition)], dtype=torch.float32)`
- `loss = F.binary_cross_entropy_with_logits(self.discriminator(z), torch.tensor([[float(accepted)]]))`
- `loss.backward()`
- `self.dopt.step()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`F.binary_cross_entropy_with_logits`, `float`, `list`, `loss.backward`, `self.discriminator`, `self.dopt.step`, `self.dopt.zero_grad`, `torch.tensor`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ConditionalGAN"]
  C --> M0["__init__"]
  C --> M1["fit"]
  C --> M2["propose"]
  C --> M3["score"]
  C --> M4["feedback"]
```
