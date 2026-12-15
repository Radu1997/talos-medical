# onkorag\workflows\bridge_store.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\workflows\bridge_store.py](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/bridge_store.py)
Source SHA-256: `7ce906f1a9df9b8513d77fe8f1ff0f85c91e736e72aa1f2fd66696c6e05308ea`

## Module documentation

Content-addressed, restartable artifact publication for the three-stage harness.

## Digests

Defined at [onkorag\workflows\bridge_store.py:24](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/bridge_store.py:24).

### Class documentation

Avoid rereading unchanged large bulk parts every time a watcher polls.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.files`.

### Method `__init__`

```python
def __init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.files = {}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `__call__`

```python
def __call__(self, path)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `path = Path(path)`
- `stat = path.stat()`
- `version = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)`
- Conditional branch: `path not in self.files or self.files[path][0] != version`.
- `return self.files[path][1]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.files[path][1]
```


Explicitly raised exceptions:

```python
raise OSError(f'File changed while hashing: {path}')
```


#### Collaborators and side effects

`OSError`, `Path`, `file_sha256`, `path.stat`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Digests"]
  C --> M0["__init__"]
  C --> M1["__call__"]
```

## Artifact

Defined at [onkorag\workflows\bridge_store.py:56](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/bridge_store.py:56).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
key: str
directory: Path
result: dict
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Artifact"]
```

## Backoff

Defined at [onkorag\workflows\bridge_store.py:62](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/bridge_store.py:62).

### Class documentation

The same inputs recently failed and are eligible for a later retry.

Inheritance: `Exception`.
Decorators: none.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Backoff"]
```

## Store

Defined at [onkorag\workflows\bridge_store.py:66](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/bridge_store.py:66).

### Class documentation

Publish immutable stage directories under a caller-held worker slot.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.digest`, `self.root`.

### Method `__init__`

```python
def __init__(self, root)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.root = Path(root).resolve()`
- `self.digest = Digests()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Digests`, `Path`, `Path(root).resolve`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `stage`

```python
def stage(self, name, identity, produce)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `key = json_digest({'stage': name, 'inputs': identity})`
- `parent = self.root / 'stages' / name`
- `parent.mkdir(parents=True, exist_ok=True)`
- `dest = parent / key`
- Conditional branch: `dest.exists()`.
- `failure = self.root / 'retries' / name / (key + '.json')`
- `previous = read_json(failure) if failure.is_file() else {}`
- Conditional branch: `time.time() < previous.get('retry_at', 0)`.
- Protected execution with handlers for Exception.
- `failure.unlink(missing_ok=True)`
- `return Artifact(key, dest, result)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
Artifact(key, dest, read_json(dest / 'result.json'))
Artifact(key, dest, result)
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid cached receipt')
raise Backoff(previous['reason'])
raise ValueError(f'{name} returned no structured result')
raise
```


#### Collaborators and side effects

`Artifact`, `Backoff`, `Path`, `ValueError`, `dest.exists`, `dest.rename`, `failure.is_file`, `failure.unlink`, `file_sha256`, `isinstance`, `json_digest`, `min`, `os.rename`, `p.is_file`, `p.relative_to`, `p.relative_to(stage).as_posix`, `parent.mkdir`, `previous.get`, `produce`, `quarantine.mkdir`, `read_json`, `sorted`, `stage.mkdir`, `stage.rglob`, `tempfile.TemporaryDirectory`, `time.time`, `type`, `uuid.uuid4`, `verify_files`, `write_json`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Store"]
  C --> M0["__init__"]
  C --> M1["stage"]
```
