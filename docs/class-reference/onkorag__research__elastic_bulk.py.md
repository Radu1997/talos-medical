# onkorag\research\elastic_bulk.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\elastic_bulk.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/elastic_bulk.py)
Source SHA-256: `fdd69450036cc207b68c6a2e874c5857a8c5efb81e5f4371ec45e27c59f54c0d`

## Module documentation

Encode strict Elasticsearch mappings and bounded gzip bulk parts for offline publication.

## BulkWriter

Defined at [onkorag\research\elastic_bulk.py:24](C:/Users/radur/Desktop/onkorag/src/onkorag/research/elastic_bulk.py:24).

### Class documentation

Bound uncompressed bytes per Elasticsearch request.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.bytes`, `self.count`, `self.file`, `self.parts`.

### Method `__init__`

```python
def __init__(self, path, index)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.path, self.index = (path, index)`
- `self.file, self.bytes, self.parts, self.count = (None, 0, 0, 0)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `add`

```python
def add(self, identity, document)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `key = hashlib.sha256(compact(identity).encode()).hexdigest()`
- `header = {'index': {'_index': self.index, '_id': key}}`
- `data = (compact(header) + '\n' + compact(document) + '\n').encode()`
- Conditional branch: `self.file is None or self.bytes + len(data) > 16 * 1024 ** 2`.
- `self.file.write(data)`
- `self.bytes += len(data)`
- `self.count += 1`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(compact(header) + '\n' + compact(document) + '\n').encode`, `compact`, `compact(identity).encode`, `gzip.open`, `hashlib.sha256`, `hashlib.sha256(compact(identity).encode()).hexdigest`, `len`, `self.close`, `self.file.write`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `close`

```python
def close(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.file`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.file.close`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["BulkWriter"]
  C --> M0["__init__"]
  C --> M1["add"]
  M1 --> M2
  C --> M2["close"]
```
