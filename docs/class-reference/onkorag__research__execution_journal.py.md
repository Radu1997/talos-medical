# onkorag\research\execution_journal.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\execution_journal.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/execution_journal.py)
Source SHA-256: `82cd65117c79a7f1ed0d77eef1524be6cb5cbbfc06ec039308a217e277961e42`

## Module documentation

Durable, metadata-only execution journal for explicitly registered tools.

## ExecutionJournal

Defined at [onkorag\research\execution_journal.py:17](C:/Users/radur/Desktop/onkorag/src/onkorag/research/execution_journal.py:17).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.path`.

### Method `__init__`

```python
def __init__(self, path)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.path = str(Path(path))`
- Context-managed execution: `self._connect()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `db.execute`, `self._connect`, `str`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_connect`

```python
def _connect(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `db = sqlite3.connect(self.path, timeout=30)`
- `db.execute('PRAGMA journal_mode=WAL')`
- `return db`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
db
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`db.execute`, `sqlite3.connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `event`

```python
def event(self, run_id, tool, status, detail=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `tool not in TOOL_BOUNDARIES or status not in {'started', 'completed', 'failed'}`.
- `payload = {'boundary': TOOL_BOUNDARIES[tool]}`
- Conditional branch: `detail in {'ValueError', 'TypeError', 'RuntimeError', 'OtherError'}`.
- Context-managed execution: `self._connect()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Unregistered tool or status')
```


#### Collaborators and side effects

`ValueError`, `db.execute`, `json.dumps`, `self._connect`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, run_id, tool, fn)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.event(run_id, tool, 'started')`
- Protected execution with handlers for Exception.
- `self.event(run_id, tool, 'completed')`
- `return result`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

```python
raise
```


#### Collaborators and side effects

`fn`, `self.event`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `evaluate`

```python
def evaluate(self, run_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self._connect()`.
- `active = {}`
- `completed = 0`
- `failed = 0`
- `violations = 0`
- Iteration: `(tool, status)` over `rows`.
- `return {'events': len(rows), 'completed_steps': completed, 'failed_steps': failed, 'unfinished_steps': sum(active.values()), 'ordering_violations': violations, 'scope': 'Execution integrity only; not clinical quality or model accuracy.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'events': len(rows), 'completed_steps': completed, 'failed_steps': failed, 'unfinished_steps': sum(active.values()), 'ordering_violations': violations, 'scope': 'Execution integrity only; not clinical quality or model accuracy.'}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`active.get`, `active.values`, `db.execute`, `db.execute('SELECT tool,status FROM events WHERE run_id=? ORDER BY seq', (run_id,)).fetchall`, `len`, `self._connect`, `sum`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ExecutionJournal"]
  C --> M0["__init__"]
  M0 --> M1
  C --> M1["_connect"]
  C --> M2["event"]
  M2 --> M1
  C --> M3["run"]
  M3 --> M2
  C --> M4["evaluate"]
  M4 --> M1
```
