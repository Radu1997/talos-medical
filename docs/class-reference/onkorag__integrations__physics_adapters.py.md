# onkorag\integrations\physics_adapters.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\integrations\physics_adapters.py](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/physics_adapters.py)
Source SHA-256: `90f8f00b5a136ffe7c0818ed1f9d1f96cf0e34c456b8667ec6d5990ebaf1917f`

## Module documentation

Injectable oracle adapters for the physics environment.

Adapters translate raw backend outputs into canonical oracle records. Backends
are injected callables so the environment can run with cached data, a mock, or
the real Boltz/xTB/FEP runners without changing the environment.

## BoltzOracle

Defined at [onkorag\integrations\physics_adapters.py:10](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/physics_adapters.py:10).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.predict`, `self.source`.

### Method `__init__`

```python
def __init__(self, predict, source='boltz')
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not callable(predict)`.
- `self.predict = predict`
- `self.source = source`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('predict must be callable')
```


#### Collaborators and side effects

`ValueError`, `callable`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `cheap`

```python
def cheap(self, smiles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `payload = dict(self.predict(smiles))`
- `payload.setdefault('source', self.source)`
- `return normalize_boltz(payload)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
normalize_boltz(payload)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`dict`, `normalize_boltz`, `payload.setdefault`, `self.predict`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `expensive`

```python
def expensive(self, smiles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.cheap(smiles)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.cheap(smiles)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.cheap`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["BoltzOracle"]
  C --> M0["__init__"]
  C --> M1["cheap"]
  C --> M2["expensive"]
  M2 --> M1
```

## XtbOracle

Defined at [onkorag\integrations\physics_adapters.py:26](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/physics_adapters.py:26).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.barrier`, `self.level`.

### Method `__init__`

```python
def __init__(self, barrier, level='GFN2-xTB')
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not callable(barrier)`.
- `self.barrier = barrier`
- `self.level = level`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('barrier must be callable')
```


#### Collaborators and side effects

`ValueError`, `callable`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `expensive`

```python
def expensive(self, smiles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `payload = dict(self.barrier(smiles))`
- `payload.setdefault('level', self.level)`
- `return normalize_xtb(payload)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
normalize_xtb(payload)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`dict`, `normalize_xtb`, `payload.setdefault`, `self.barrier`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["XtbOracle"]
  C --> M0["__init__"]
  C --> M1["expensive"]
```

## FepOracle

Defined at [onkorag\integrations\physics_adapters.py:39](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/physics_adapters.py:39).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.delta`, `self.method`.

### Method `__init__`

```python
def __init__(self, delta, method='MBAR')
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not callable(delta)`.
- `self.delta = delta`
- `self.method = method`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('delta must be callable')
```


#### Collaborators and side effects

`ValueError`, `callable`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `expensive`

```python
def expensive(self, smiles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `payload = dict(self.delta(smiles))`
- `payload.setdefault('method', self.method)`
- `return normalize_fep(payload)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
normalize_fep(payload)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`dict`, `normalize_fep`, `payload.setdefault`, `self.delta`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["FepOracle"]
  C --> M0["__init__"]
  C --> M1["expensive"]
```
