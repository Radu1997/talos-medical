# onkorag\research\parallel_cases.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\parallel_cases.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/parallel_cases.py)
Source SHA-256: `10e409bd90b4238e48a22a6b9dc55268fc64f6a8c65fd247f353c23230ee0cfb`

## Module documentation

Bounded case inference; ordered main-thread policy/checkpoint commits.

## CaseBatch

Defined at [onkorag\research\parallel_cases.py:6](C:/Users/radur/Desktop/onkorag/src/onkorag/research/parallel_cases.py:6).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.pending`, `self.pool`, `self.workers`.

### Method `__init__`

```python
def __init__(self, workers=2)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not 1 <= workers <= 4`.
- `self.workers = workers`
- `self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix='patient')`
- `self.pending = {}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Supported concurrency is between 1 and 4')
```


#### Collaborators and side effects

`ThreadPoolExecutor`, `ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `obtain`

```python
def obtain(self, index, rows, key, completed, factory)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `current = key(rows[index])`
- Conditional branch: `current not in self.pending`.
- `future = self.pending[current]`
- `result = future.result()`
- `del self.pending[current]`
- `return result`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

```python
raise RuntimeError('Do not advance the policy snapshot with uncommitted cases')
```


#### Collaborators and side effects

`RuntimeError`, `factory`, `future.result`, `key`, `self.pool.submit`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `close`

```python
def close(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.pool.shutdown(wait=True, cancel_futures=True)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.pool.shutdown`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CaseBatch"]
  C --> M0["__init__"]
  C --> M1["obtain"]
  C --> M2["close"]
```
