# onkorag\development\specialists.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\specialists.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/specialists.py)
Source SHA-256: `beb46b8310fe14a04adbf0a2b38fd9ad6ff000e2bd319b09844b4b75a5904ebc`

## Module documentation

Durable specialist orchestration. The reasoning supervisor decides; DeepSeek implements contracts.

## Result

Defined at [onkorag\development\specialists.py:30](C:/Users/radur/Desktop/onkorag/src/onkorag/development/specialists.py:30).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
value: object = None
errors: tuple = ()
```


Instance attributes assigned directly in this class: none detected.

### Method `map`

```python
def map(self, fn)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self if self.errors else Result(fn(self.value))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self if self.errors else Result(fn(self.value))
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Result`, `fn`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `bind`

```python
def bind(self, fn)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.errors`.
- `result = fn(self.value)`
- Conditional branch: `not isinstance(result, Result)`.
- `return result`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
result
```


Explicitly raised exceptions:

```python
raise TypeError('bind requires Result')
```


#### Collaborators and side effects

`TypeError`, `fn`, `isinstance`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Result"]
  C --> M0["map"]
  C --> M1["bind"]
```

## SpecialistHarness

Defined at [onkorag\development\specialists.py:41](C:/Users/radur/Desktop/onkorag/src/onkorag/development/specialists.py:41).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 10. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.path`, `self.root`.

### Method `__init__`

```python
def __init__(self, root)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.root = Path(root).resolve()`
- `self.path = self.root / 'data/development-agent/specialists.sqlite'`
- `self.path.parent.mkdir(parents=True, exist_ok=True)`
- Context-managed execution: `self.db()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `Path(root).resolve`, `db.executescript`, `self.db`, `self.path.parent.mkdir`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `db`

```python
def db(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return sqlite3.connect(self.path, timeout=20)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
sqlite3.connect(self.path, timeout=20)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`sqlite3.connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `trace`

```python
def trace(self, db, event, entity, detail)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `db.execute('INSERT INTO traces(event,entity,detail,created) VALUES(?,?,?,?)', (event, entity, json.dumps(detail, sort_keys=True), time.time()))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`db.execute`, `json.dumps`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `send`

```python
def send(self, sender, recipient, kind, payload)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `kind not in ROUTES.get((sender, recipient), set())`.
- Conditional branch: `not isinstance(payload, dict) or payload.get('population') != 'breast'`.
- Conditional branch: `not payload.get('provenance')`.
- `from .variant_evidence import attach as _attach_variant_evidence`
- `payload = _attach_variant_evidence(payload)`
- Conditional branch: `kind in {'structure', 'study', 'interaction', 'candidate_feedback', 'cohort', 'field_patch', 'longitudinal_rule_set'}`.
- `hop = payload.get('hop', 0)`
- Conditional branch: `type(hop) != int or not 0 <= hop <= 12`.
- Conditional branch: `kind == 'growth_request' and payload.get('max_administered_therapies') != 2`.
- `body = json.dumps(payload, sort_keys=True, allow_nan=False)`
- `key = hashlib.sha256((sender + recipient + kind + body).encode()).hexdigest()`
- Context-managed execution: `self.db()`.
- `return key`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
key
```


Explicitly raised exceptions:

```python
raise ValueError('Unsupported specialist route')
raise ValueError('Breast-only payload required')
raise ValueError('Provenance required')
raise ValueError('Incomplete artifact: ' + json.dumps(verdict))
raise ValueError('Feedback hop budget exceeded')
raise ValueError('Growth must cap therapy episodes at two')
```


#### Collaborators and side effects

`(sender + recipient + kind + body).encode`, `ROUTES.get`, `ValueError`, `_attach_variant_evidence`, `assess_artifact`, `db.execute`, `hashlib.sha256`, `hashlib.sha256((sender + recipient + kind + body).encode()).hexdigest`, `isinstance`, `json.dumps`, `payload.get`, `self.db`, `self.trace`, `set`, `time.time`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `ready_inputs`

```python
def ready_inputs(self, role, case_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `role not in ROLES or not isinstance(case_id, str) or (not case_id)`.
- `required = {'training_data': {'growth_request'}, 'drug_interaction': {'study', 'structure'}, 'drug_synthesis': {'study', 'interaction'}}.get(role, set())`
- Context-managed execution: `self.db()`.
- `inputs = {kind: json.loads(body) for kind, body in rows if json.loads(body).get('case_id') == case_id}`
- `missing = sorted(required - set(inputs))`
- `return Result(inputs, tuple(missing)) if inputs else Result(errors=('No case-matched input',))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
Result(inputs, tuple(missing)) if inputs else Result(errors=('No case-matched input',))
```


Explicitly raised exceptions:

```python
raise ValueError('Role and case id required')
```


#### Collaborators and side effects

`Result`, `ValueError`, `db.execute`, `db.execute('SELECT kind,payload FROM messages WHERE recipient=? ORDER BY created', (role,)).fetchall`, `isinstance`, `json.loads`, `json.loads(body).get`, `self.db`, `set`, `sorted`, `tuple`, `{'training_data': {'growth_request'}, 'drug_interaction': {'study', 'structure'}, 'drug_synthesis': {'study', 'interaction'}}.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `add_rule`

```python
def add_rule(self, rule, *, reviewed=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .rule_contract import validate_rule`
- `verdict = validate_rule(rule)`
- Conditional branch: `not reviewed or not verdict['valid']`.
- `body = json.dumps(rule, sort_keys=True, allow_nan=False)`
- `version = hashlib.sha256(body.encode()).hexdigest()`
- Context-managed execution: `self.db()`.
- `return version`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
version
```


Explicitly raised exceptions:

```python
raise ValueError('Reviewed valid rule required: ' + str(verdict['errors']))
raise ValueError('Rule revisions require a new versioned id')
```


#### Collaborators and side effects

`ValueError`, `body.encode`, `db.execute`, `db.execute('SELECT version FROM rules WHERE id=?', (rule['id'],)).fetchone`, `hashlib.sha256`, `hashlib.sha256(body.encode()).hexdigest`, `json.dumps`, `self.db`, `str`, `validate_rule`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `compile`

```python
def compile(self, role, contract, *, supervisor_approved=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `role not in ROLES or not supervisor_approved`.
- Iteration: `key` over `('id', 'question', 'spec', 'file', 'tests', 'acceptance')`.
- Conditional branch: `not isinstance(contract['tests'], list) or not isinstance(contract['acceptance'], list)`.
- `rel = Path(contract['file'])`
- `target = (self.root / rel).resolve()`
- Conditional branch: `rel.is_absolute() or not target.is_relative_to(self.root / 'src/onkorag') or target.suffix != '.py'`.
- Conditional branch: `'development' in rel.parts and rel.name not in {'rule_contract.py', 'specialist_rules.py', 'specialist_artifacts.py'}`.
- Iteration: `test` over `contract['tests']`.
- `deps = contract.get('depends_on', [])`
- Conditional branch: `not isinstance(deps, list) or contract['id'] in deps`.
- `test_hashes = {test: hashlib.sha256((self.root / test).read_bytes()).hexdigest() for test in contract['tests']}`
- `payload = {**contract, 'test_hashes': test_hashes, 'spec': contract['spec'] + '\nAcceptance criteria: ' + json.dumps(contract['acceptance']) + '\nPure code only; no patient data, credentials, IO or scientific planning.'}`
- `body = json.dumps(payload, sort_keys=True)`
- Context-managed execution: `self.db()`.
- `return contract['id']`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
contract['id']
```


Explicitly raised exceptions:

```python
raise ValueError('Supervisor-approved specialist contract required')
raise ValueError('Missing compiler field: ' + key)
raise ValueError('Lists required')
raise ValueError('Target outside implementation boundary')
raise ValueError('Generated code cannot change its controller')
raise ValueError('Independent existing tests required')
raise ValueError('Invalid dependencies')
raise ValueError('Unknown dependency')
raise ValueError('Immutable contract id reused')
```


#### Collaborators and side effects

`(self.root / rel).resolve`, `(self.root / test).read_bytes`, `(self.root / test).resolve`, `Path`, `ValueError`, `contract.get`, `db.execute`, `db.execute('SELECT 1 FROM contracts WHERE id=?', (dependency,)).fetchone`, `db.execute('SELECT spec,role FROM contracts WHERE id=?', (contract['id'],)).fetchone`, `hashlib.sha256`, `hashlib.sha256((self.root / test).read_bytes()).hexdigest`, `isinstance`, `json.dumps`, `path.is_file`, `path.is_relative_to`, `rel.is_absolute`, `self.db`, `self.trace`, `target.is_relative_to`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `register_next_backlog`

```python
def register_next_backlog(self, backlog_path)
```

Decorators: none.

Register the next unconsumed backlog contract; returns True if one was added.

#### Implementation behavior

- `path = Path(backlog_path)`
- Conditional branch: `not path.is_file()`.
- Protected execution with handlers for (OSError, ValueError).
- `entries = data.get('contracts', []) if isinstance(data, dict) else []`
- Context-managed execution: `self.db()`.
- Iteration: `entry` over `entries`.
- `return False`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
False
True
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `contract.get`, `data.get`, `db.execute`, `db.execute('SELECT id FROM contracts').fetchall`, `entry.get`, `isinstance`, `json.loads`, `path.is_file`, `path.read_text`, `self.compile`, `self.db`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `restore_ready`

```python
def restore_ready(self, registry, lookup)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.db()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
ready
```


Explicitly raised exceptions:

```python
raise ValueError('Independent tests changed; supervisor must recompile a new contract')
```


#### Collaborators and side effects

`(lookup(d) or {}).get`, `(self.root / p).read_bytes`, `ValueError`, `all`, `any`, `candidate['test_hashes'].items`, `db.execute`, `db.execute('SELECT id,spec,deps,status,role FROM contracts ORDER BY created,id').fetchall`, `hashlib.sha256`, `hashlib.sha256((self.root / p).read_bytes()).hexdigest`, `json.loads`, `lookup`, `self.db`, `self.trace`, `task.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `snapshot`

```python
def snapshot(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.db()`.
- `seed_path = self.root / 'data/development-agent/specialist-seeds.json'`
- `seeds = json.loads(seed_path.read_text(encoding='utf-8')).get('seeds', []) if seed_path.exists() else []`
- `return {'seeds': seeds, 'population': 'breast', 'reasoning_owner': 'Configured reasoning supervisor', 'implementation_owner': 'DeepSeek', 'roles': ROLES, 'routes': [{'from': a, 'to': b, 'artifacts': sorted(c)} for (a, b), c in ROUTES.items()], 'contracts': tasks, 'messages': messages, 'metrics': counts, 'execution': 'Specialist contracts use the existing sequential, stoppable patch controller; domain simulations require explicit adapters.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'seeds': seeds, 'population': 'breast', 'reasoning_owner': 'Configured reasoning supervisor', 'implementation_owner': 'DeepSeek', 'roles': ROLES, 'routes': [{'from': a, 'to': b, 'artifacts': sorted(c)} for (a, b), c in ROUTES.items()], 'contracts': tasks, 'messages': messages, 'metrics': counts, 'execution': 'Specialist contracts use the existing sequential, stoppable patch controller; domain simulations require explicit adapters.'}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`ROUTES.items`, `db.execute`, `db.execute('SELECT count(*) FROM ' + table).fetchone`, `json.loads`, `json.loads(seed_path.read_text(encoding='utf-8')).get`, `seed_path.exists`, `seed_path.read_text`, `self.db`, `sorted`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["SpecialistHarness"]
  C --> M0["__init__"]
  M0 --> M1
  C --> M1["db"]
  C --> M2["trace"]
  C --> M3["send"]
  M3 --> M1
  M3 --> M2
  C --> M4["ready_inputs"]
  M4 --> M1
  C --> M5["add_rule"]
  M5 --> M1
  C --> M6["compile"]
  M6 --> M1
  M6 --> M2
  C --> M7["register_next_backlog"]
  M7 --> M6
  M7 --> M1
  C --> M8["restore_ready"]
  M8 --> M1
  M8 --> M2
  C --> M9["snapshot"]
  M9 --> M1
```
