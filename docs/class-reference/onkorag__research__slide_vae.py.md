# onkorag\research\slide_vae.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\slide_vae.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/slide_vae.py)
Source SHA-256: `f3f83d242760a63220b1e75a082e28a3794b8bacf8b291cb713e59f9af87285b`

## Module documentation

Real-slide conditional VAE. Binary variant features; independent donor holdout.

## architecture.<locals>.CVAE

Defined at [onkorag\research\slide_vae.py:76](C:/Users/radur/Desktop/onkorag/src/onkorag/research/slide_vae.py:76).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `nn.Module`.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.condition`, `self.decoder`, `self.encoder`, `self.fc`, `self.lv`, `self.mu`.

### Method `__init__`

```python
def __init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `super().__init__()`
- `self.encoder = nn.Sequential(nn.Conv2d(3, 16, 4, 2, 1), nn.ReLU(), nn.Conv2d(16, 32, 4, 2, 1), nn.ReLU(), nn.Conv2d(32, 64, 4, 2, 1), nn.ReLU(), nn.Flatten())`
- `self.condition = nn.Linear(features, 32, bias=False)`
- `self.mu = nn.Linear(flat + 32, latent)`
- `self.lv = nn.Linear(flat + 32, latent)`
- `self.fc = nn.Linear(latent + 32, flat)`
- `self.decoder = nn.Sequential(nn.ConvTranspose2d(64, 32, 4, 2, 1), nn.ReLU(), nn.ConvTranspose2d(32, 16, 4, 2, 1), nn.ReLU(), nn.ConvTranspose2d(16, 3, 4, 2, 1), nn.Sigmoid())`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`nn.Conv2d`, `nn.ConvTranspose2d`, `nn.Flatten`, `nn.Linear`, `nn.ReLU`, `nn.Sequential`, `nn.Sigmoid`, `super`, `super().__init__`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `decode`

```python
def decode(self, z, c)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.decoder(self.fc(torch.cat([z, self.condition(c)], 1)).reshape(-1, 64, side, side))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.decoder(self.fc(torch.cat([z, self.condition(c)], 1)).reshape(-1, 64, side, side))
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.condition`, `self.decoder`, `self.fc`, `self.fc(torch.cat([z, self.condition(c)], 1)).reshape`, `torch.cat`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `forward`

```python
def forward(self, x, c, sample=True)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `h = torch.cat([self.encoder(x), self.condition(c)], 1)`
- `mu = self.mu(h)`
- `lv = self.lv(h).clamp(-8, 8)`
- `z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv) if sample else mu`
- `return (self.decode(z, c), mu, lv)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(self.decode(z, c), mu, lv)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.condition`, `self.decode`, `self.encoder`, `self.lv`, `self.lv(h).clamp`, `self.mu`, `torch.cat`, `torch.exp`, `torch.randn_like`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["architecture.<locals>.CVAE"]
  C --> M0["__init__"]
  C --> M1["decode"]
  C --> M2["forward"]
  M2 --> M1
```
