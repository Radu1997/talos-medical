# onkorag\research\careplan_harness.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\careplan_harness.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/careplan_harness.py)
Source SHA-256: `59ce0f4ab0616cb310f992b6f92f03abacf480b6718b6d5442a3bc9667e22303`

## Module documentation

Durable single-patient job controller.

The caller chooses a private SQLite file. Results may contain sensitive health
information. An interrupted inference has an unknown external outcome and must
be explicitly released before a retry; calls are never claimed to be exactly-once.

## RunConflict

Defined at [onkorag\research\careplan_harness.py:17](C:/Users/radur/Desktop/onkorag/src/onkorag/research/careplan_harness.py:17).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `RuntimeError`.
Decorators: none.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RunConflict"]
```

## CareplanHarness

Defined at [onkorag\research\careplan_harness.py:21](C:/Users/radur/Desktop/onkorag/src/onkorag/research/careplan_harness.py:21).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 7. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.path`, `self.secret`.

### Method `__init__`

```python
def __init__(self, path, secret)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not isinstance(secret, bytes) or len(secret) < 32`.
- `self.path = str(path)`
- `self.secret = secret`
- Context-managed execution: `self._db()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Harness secret must contain at least 32 bytes')
```


#### Collaborators and side effects

`ValueError`, `db.execute`, `isinstance`, `len`, `self._db`, `str`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_db`

```python
def _db(self)
```

Decorators: `contextmanager`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `db = sqlite3.connect(self.path, timeout=30, isolation_level=None)`
- Protected execution with handlers for .

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`db.close`, `db.execute`, `sqlite3.connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fingerprint`

```python
def fingerprint(self, inputs)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `data = json.dumps(inputs, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()`
- `return hmac.new(self.secret, data, hashlib.sha256).hexdigest()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
hmac.new(self.secret, data, hashlib.sha256).hexdigest()
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`hmac.new`, `hmac.new(self.secret, data, hashlib.sha256).hexdigest`, `json.dumps`, `json.dumps(inputs, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_event`

```python
def _event(self, db, run_id, event)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `db.execute('INSERT INTO harness_events (run_id,event,at) VALUES (?,?,?)', (run_id, event, time.time()))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`db.execute`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, inputs, worker, *, run_id=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `run_id = run_id or uuid.uuid4().hex`
- Conditional branch: `not isinstance(run_id, str) or not run_id or len(run_id) > 100`.
- `fingerprint = self.fingerprint(inputs)`
- Context-managed execution: `self._db()`.
- Protected execution with handlers for Exception.
- Context-managed execution: `self._db()`.
- `return {'run_id': run_id, 'result': result, 'reused': False}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'run_id': run_id, 'result': json.loads(row[2]), 'reused': True}
{'run_id': run_id, 'result': result, 'reused': False}
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid run id')
raise RunConflict('Inputs or configuration changed for this run')
raise RunConflict('Run is ' + row[1] + '; explicit recovery is required before retry')
raise
raise RunConflict('Run state changed during execution')
```


#### Collaborators and side effects

`RunConflict`, `ValueError`, `db.execute`, `db.execute('SELECT fingerprint,status,result,attempt FROM harness_runs WHERE id=?', (run_id,)).fetchone`, `hmac.compare_digest`, `isinstance`, `json.dumps`, `json.loads`, `len`, `self._db`, `self._event`, `self.fingerprint`, `time.time`, `uuid.uuid4`, `worker`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `release_for_retry`

```python
def release_for_retry(self, run_id, inputs, *, acknowledge_unknown_external_outcome=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not acknowledge_unknown_external_outcome`.
- Context-managed execution: `self._db()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Explicit acknowledgement required; ensure the previous worker has stopped')
raise RunConflict('Inputs or configuration changed for this run')
raise RunConflict('Run is not recoverable')
```


#### Collaborators and side effects

`RunConflict`, `ValueError`, `db.execute`, `db.execute('SELECT fingerprint FROM harness_runs WHERE id=?', (run_id,)).fetchone`, `hmac.compare_digest`, `self._db`, `self._event`, `self.fingerprint`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `inspect`

```python
def inspect(self, run_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self._db()`.
- Conditional branch: `row is None`.
- `return {'run_id': run_id, 'status': row[0], 'attempt': row[1], 'updated': row[2], 'evaluation': {'events': len(events), 'starts': events.count('started'), 'completions': events.count('completed'), 'failures': events.count('failed'), 'retries_authorized': events.count('retry_authorized'), 'scope': 'Operational only; no clinical quality assessment.'}}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'run_id': run_id, 'status': row[0], 'attempt': row[1], 'updated': row[2], 'evaluation': {'events': len(events), 'starts': events.count('started'), 'completions': events.count('completed'), 'failures': events.count('failed'), 'retries_authorized': events.count('retry_authorized'), 'scope': 'Operational only; no clinical quality assessment.'}}
```


Explicitly raised exceptions:

```python
raise KeyError('Unknown run')
```


#### Collaborators and side effects

`KeyError`, `db.execute`, `db.execute('SELECT status,attempt,updated FROM harness_runs WHERE id=?', (run_id,)).fetchone`, `events.count`, `len`, `self._db`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CareplanHarness"]
  C --> M0["__init__"]
  M0 --> M1
  C --> M1["_db"]
  C --> M2["fingerprint"]
  C --> M3["_event"]
  C --> M4["run"]
  M4 --> M1
  M4 --> M3
  M4 --> M2
  C --> M5["release_for_retry"]
  M5 --> M1
  M5 --> M3
  M5 --> M2
  C --> M6["inspect"]
  M6 --> M1
```
