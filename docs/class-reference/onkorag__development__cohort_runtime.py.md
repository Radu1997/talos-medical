# onkorag\development\cohort_runtime.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\cohort_runtime.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/cohort_runtime.py)
Source SHA-256: `a465e86da9e4197d6407039d8b663676c5a4f3e5abf8b492f72a258d0baab41d`

## Module documentation

Bridge persisted subgoals to explicitly registered executors; no adapters.

## CohortRuntime

Defined at [onkorag\development\cohort_runtime.py:7](C:/Users/radur/Desktop/onkorag/src/onkorag/development/cohort_runtime.py:7).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 6. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.executor`, `self.operation_lock`.

### Method `__init__`

```python
def __init__(self, database, handlers, stop_event, operation_lock=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.executor = Executor(database, handlers, stop_event)`
- `self.operation_lock = operation_lock or threading.RLock()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Executor`, `threading.RLock`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `sync`

```python
def sync(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.executor.connect()`.
- `self.executor.seed([{'id': k, 'role': r, 'depends_on': json.loads(d), 'objective': o, 'status': s} for k, r, d, o, s in rows if r in {'variant_mapping', 'training_data', 'research'}])`
- Context-managed execution: `self.executor.connect()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`db.execute`, `db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cohort_subgoals'").fetchone`, `db.execute('SELECT id,role,deps,objective,status FROM cohort_subgoals ORDER BY created,id').fetchall`, `db.execute('SELECT id,task FROM execution_tasks').fetchall`, `json.loads`, `self.executor.connect`, `self.executor.seed`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `reset_crashed_claims`

```python
def reset_crashed_claims(self)
```

Decorators: none.

Clear running claims left by a crash/restart so select_next can proceed.

#### Implementation behavior

- Context-managed execution: `self.executor.connect()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`body.get`, `db.execute`, `db.execute('SELECT id, task FROM execution_tasks WHERE token IS NOT NULL').fetchall`, `json.dumps`, `json.loads`, `self.executor.connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `queue_reviewed`

```python
def queue_reviewed(self, task_id)
```

Decorators: none.

Explicit supervisor transition only; never invoked by tick or Start.

#### Implementation behavior

- Context-managed execution: `self.operation_lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Unknown subgoal')
raise ValueError('Subgoal is not awaiting supervisor')
```


#### Collaborators and side effects

`ValueError`, `db.execute`, `db.execute('SELECT task FROM execution_tasks WHERE id=?', (task_id,)).fetchone`, `json.dumps`, `json.loads`, `self.executor.connect`, `self.sync`, `task.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `snapshot`

```python
def snapshot(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `state = self.executor.snapshot()`
- `state['unimplemented_handlers'] = [t['id'] for t in state['tasks'] if not callable(self.executor.handlers.get(t['id'])) and t.get('status') != 'completed']`
- `return state`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
state
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`callable`, `self.executor.handlers.get`, `self.executor.snapshot`, `t.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `tick`

```python
def tick(self, code_work_pending=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.operation_lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'waiting_for_code_work'}
{'status': 'stopped'}
{**result, 'execution': self.snapshot()}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.executor.run_once`, `self.executor.stop_event.is_set`, `self.snapshot`, `self.sync`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CohortRuntime"]
  C --> M0["__init__"]
  C --> M1["sync"]
  C --> M2["reset_crashed_claims"]
  C --> M3["queue_reviewed"]
  M3 --> M1
  C --> M4["snapshot"]
  C --> M5["tick"]
  M5 --> M4
  M5 --> M1
```
