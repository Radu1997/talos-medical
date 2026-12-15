# onkorag\development\cohort_executor.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\cohort_executor.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/cohort_executor.py)
Source SHA-256: `6f779673f036d568905719861606c26c02248a57f6dd4e9b84d4352f378e498a`

## Module documentation

Durable single-worker execution bridge with explicitly injected handlers.

No default handlers, external clients or patient input adapters are provided.
A crashed running claim stays running until reviewed; it is never retried blindly.

## Executor

Defined at [onkorag\development\cohort_executor.py:12](C:/Users/radur/Desktop/onkorag/src/onkorag/development/cohort_executor.py:12).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.database`, `self.handlers`, `self.max_attempts`, `self.stop_event`.

### Method `__init__`

```python
def __init__(self, database, handlers, stop_event, max_attempts=2)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.database = str(database)`
- `self.handlers = dict(handlers)`
- `self.stop_event = stop_event`
- `self.max_attempts = max_attempts`
- `select_next([], max_attempts)`
- Context-managed execution: `self.connect()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`db.execute`, `dict`, `select_next`, `self.connect`, `str`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `connect`

```python
def connect(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return sqlite3.connect(self.database, timeout=60)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
sqlite3.connect(self.database, timeout=60)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`sqlite3.connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `seed`

```python
def seed(self, tasks)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `select_next(tasks, self.max_attempts)`
- Context-managed execution: `self.connect()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`db.execute`, `enumerate`, `json.dumps`, `select_next`, `self.connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `snapshot`

```python
def snapshot(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.connect()`.
- `missing = [t['id'] for t in tasks if t.get('status') in ('pending', 'queued', 'failed') and (not callable(self.handlers.get(t['id'])))]`
- `dispatch = [{**t, 'status': 'pending_supervisor'} if t['id'] in missing else t for t in tasks]`
- `return {'tasks': tasks, 'scheduling': select_next(dispatch, self.max_attempts), 'missing_handlers': missing, 'stopped': self.stop_event.is_set()}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'tasks': tasks, 'scheduling': select_next(dispatch, self.max_attempts), 'missing_handlers': missing, 'stopped': self.stop_event.is_set()}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`callable`, `db.execute`, `json.loads`, `select_next`, `self.connect`, `self.handlers.get`, `self.stop_event.is_set`, `t.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run_once`

```python
def run_once(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.stop_event.is_set()`.
- `token = uuid.uuid4().hex`
- Context-managed execution: `self.connect()`.
- Protected execution with handlers for Exception.
- Context-managed execution: `self.connect()`.
- `return {'status': finished['status'], 'task_id': key}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'stopped'}
{'status': 'waiting', 'scheduling': decision, 'missing_handlers': [t['id'] for t in rows if t.get('status') in ('pending', 'queued', 'failed') and (not callable(self.handlers.get(t['id'])))]}
{'status': finished['status'], 'task_id': key}
```


Explicitly raised exceptions:

```python
raise RuntimeError('Execution claim changed; result was not recorded')
```


#### Collaborators and side effects

`RuntimeError`, `apply_result`, `callable`, `db.execute`, `json.dumps`, `json.loads`, `next`, `select_next`, `self.connect`, `self.handlers.get`, `self.handlers[key]`, `self.stop_event.is_set`, `t.get`, `task.get`, `uuid.uuid4`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Executor"]
  C --> M0["__init__"]
  M0 --> M1
  C --> M1["connect"]
  C --> M2["seed"]
  M2 --> M1
  C --> M3["snapshot"]
  M3 --> M1
  C --> M4["run_once"]
  M4 --> M1
```
