# onkorag\development\controller.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\controller.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/controller.py)
Source SHA-256: `8c394dbf8f10539105d7ff02bf899bf10988bcd4bcb2b913819a2664f6f41c70`

## Module documentation

Continuous, scope-bounded development controller with rollback and stop.

## Controller

Defined at [onkorag\development\controller.py:7](C:/Users/radur/Desktop/onkorag/src/onkorag/development/controller.py:7).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 19. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.allow_compiler`, `self.attempts`, `self.boltz_authorized`, `self.cohort_runtime`, `self.exhausted`, `self.local_only`, `self.lock`, `self.next_assessment`, `self.operation_lock`, `self.owner`, `self.retry_after`, `self.roles`, `self.signatures`, `self.state`, `self.stop_event`, `self.supervisor`, `self.thread`.

### Method `__init__`

```python
def __init__(self, roles=None, cohort_handlers=None, local_only=False, allow_compiler=None, fold_jobs=None, supervisor=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .specialists import ROLES`
- `self.supervisor = supervisor`
- Conditional branch: `supervisor is not None and roles is not None and (set(supervisor.roles) != (set(roles.split(',')) if isinstance(roles, str) else set(roles)))`.
- `configured = os.getenv('ONKORAG_DEVELOPMENT_ROLES', 'variant_mapping') if roles is None else roles`
- `self.roles = set(configured.split(',')) if isinstance(configured, str) else set(configured)`
- Conditional branch: `not self.roles or not self.roles.issubset(ROLES)`.
- `self.lock = threading.RLock()`
- `self.stop_event = threading.Event()`
- `self.thread = None`
- `self.state = {'status': 'stopped', 'task': None, 'cycles': 0, 'integrated': 0, 'rollbacks': 0, 'message': 'Press Start to run the scoped improvement loop.'}`
- `self.attempts = {}`
- `self.exhausted = set()`
- `self.signatures = {}`
- `self.owner = None`
- `self.next_assessment = 0`
- `self.retry_after = {}`
- `self.operation_lock = threading.RLock()`
- `self.cohort_runtime = None`
- `self.local_only = local_only`
- `self.allow_compiler = not local_only if allow_compiler is None else allow_compiler`
- Conditional branch: `type(self.allow_compiler) is not bool`.
- Conditional branch: `local_only and cohort_handlers is None`.
- `self.boltz_authorized = fold_jobs is not None`
- Conditional branch: `fold_jobs is not None`.
- Conditional branch: `cohort_handlers is not None`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Supervisor and controller roles must match')
raise ValueError('Explicit known specialist roles required')
raise ValueError('allow_compiler must be boolean')
```


#### Collaborators and side effects

`CohortRuntime`, `ValueError`, `cellular_potts_tissue_handler`, `cohort_imputation_handler`, `configured.split`, `coverage_uncertainty_handler`, `dict`, `fold_handler`, `inventory_handler`, `isinstance`, `minimal_genomics_handler`, `os.getenv`, `public_evidence_handler`, `regulatory_annotation_handler`, `roles.split`, `self.cohort_runtime.reset_crashed_claims`, `self.roles.issubset`, `sequence_handler`, `set`, `spatial_embedding_handler`, `splice_isoform_fold_handler`, `threading.Event`, `threading.RLock`, `training_bridge_handler`, `tumour_projection_handler`, `type`, `uncertainty_heatmap_handler`, `variant_effect_vector_handler`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `snapshot`

```python
def snapshot(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .cohort_plan import snapshot`
- Context-managed execution: `self.lock`.
- Context-managed execution: `agent.connect()`.
- `state['session_integrated'] = state.get('integrated', 0)`
- `state['integrated'] = verified`
- `return {**state, 'active_roles': sorted(self.roles), 'local_only': self.local_only, 'allow_compiler': self.allow_compiler, 'boltz_authorized': self.boltz_authorized, 'provider_policy': ('Approved scoped DeepSeek code compilation enabled; ' if self.allow_compiler else 'Code compilation disabled; ') + ('verified mutant sequences may use configured Boltz; AlphaGenome regulatory annotation enabled' if self.boltz_authorized else 'patient processing uses local handlers only; external inference disabled'), 'fold_blocker': None if self.boltz_authorized else 'Local Boltz runtime unavailable; external fallback disabled', 'cohort_plan': snapshot(agent.ROOT), 'cohort_execution': self.cohort_runtime.snapshot() if self.cohort_runtime else {'status': 'not_connected', 'missing_handlers': []}, 'supervisor': self.supervisor.snapshot() if self.supervisor else {'status': 'manual', 'model': None, 'decisions': 0}}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{**state, 'active_roles': sorted(self.roles), 'local_only': self.local_only, 'allow_compiler': self.allow_compiler, 'boltz_authorized': self.boltz_authorized, 'provider_policy': ('Approved scoped DeepSeek code compilation enabled; ' if self.allow_compiler else 'Code compilation disabled; ') + ('verified mutant sequences may use configured Boltz; AlphaGenome regulatory annotation enabled' if self.boltz_authorized else 'patient processing uses local handlers only; external inference disabled'), 'fold_blocker': None if self.boltz_authorized else 'Local Boltz runtime unavailable; external fallback disabled', 'cohort_plan': snapshot(agent.ROOT), 'cohort_execution': self.cohort_runtime.snapshot() if self.cohort_runtime else {'status': 'not_connected', 'missing_handlers': []}, 'supervisor': self.supervisor.snapshot() if self.supervisor else {'status': 'manual', 'model': None, 'decisions': 0}}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`agent.connect`, `db.execute`, `db.execute("SELECT COUNT(*) FROM tasks WHERE status='verified'").fetchone`, `dict`, `self.cohort_runtime.snapshot`, `self.supervisor.snapshot`, `snapshot`, `sorted`, `state.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `scoped_tasks`

```python
def scoped_tasks(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .specialists import SpecialistHarness`
- `harness = SpecialistHarness(agent.ROOT)`
- Context-managed execution: `harness.db()`.
- `tasks = {}`
- Iteration: `(key, role, body, deps)` over `rows`.
- `agent.TASKS.update(tasks)`
- `return tasks`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
tasks
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(agent.ROOT / p).read_bytes`, `(agent.get(d) or {}).get`, `SpecialistHarness`, `agent.TASKS.update`, `agent.get`, `all`, `any`, `contract['test_hashes'].items`, `db.execute`, `db.execute('SELECT id,role,spec,deps FROM contracts ORDER BY created,id').fetchall`, `harness.db`, `hashlib.sha256`, `hashlib.sha256((agent.ROOT / p).read_bytes()).hexdigest`, `json.loads`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `supervisor_context`

```python
def supervisor_context(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .specialists import SpecialistHarness`
- `harness = SpecialistHarness(agent.ROOT)`
- `specialists = harness.snapshot()`
- `tasks = [{'id': key, 'status': (agent.get(key) or {}).get('status', 'queued')} for key in sorted(agent.TASKS)[:40]]`
- `subgoals = [{'id': g['id'], 'role': g.get('role'), 'status': g.get('status'), 'depends_on': g.get('depends_on', [])} for g in (self.cohort_runtime.snapshot().get('tasks', []) if self.cohort_runtime else [])][:40]`
- `contracts = [{'id': t['id'], 'role': t['role'], 'status': t['status']} for t in specialists['contracts'] if t['role'] in self.roles][:40]`
- `messages = [{'id': m['id'], 'from': m['from'], 'to': m['to'], 'kind': m['kind']} for m in specialists['messages'][:20]]`
- `refs = {x['id'] for x in tasks + subgoals + contracts + messages}`
- `return {'active_roles': sorted(self.roles), 'controller': {'status': self.state['status'], 'cycles': self.state['cycles'], 'integrated': self.state['integrated'], 'rollbacks': self.state['rollbacks']}, 'tasks': tasks, 'subgoals': subgoals, 'contracts': contracts, 'messages': messages, 'evidence_refs': sorted(refs)}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'active_roles': sorted(self.roles), 'controller': {'status': self.state['status'], 'cycles': self.state['cycles'], 'integrated': self.state['integrated'], 'rollbacks': self.state['rollbacks']}, 'tasks': tasks, 'subgoals': subgoals, 'contracts': contracts, 'messages': messages, 'evidence_refs': sorted(refs)}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(agent.get(key) or {}).get`, `SpecialistHarness`, `agent.get`, `g.get`, `harness.snapshot`, `self.cohort_runtime.snapshot`, `self.cohort_runtime.snapshot().get`, `sorted`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `supervisor_assessment`

```python
def supervisor_assessment(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.supervisor is None or not hasattr(self.supervisor, 'assessment')`.
- `return self.supervisor.assessment(self.supervisor_context())`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.supervisor.assessment(self.supervisor_context())
```


Explicitly raised exceptions:

```python
raise ValueError('External supervisor session is not configured')
```


#### Collaborators and side effects

`ValueError`, `hasattr`, `self.supervisor.assessment`, `self.supervisor_context`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `submit_supervisor_decision`

```python
def submit_supervisor_decision(self, body)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.supervisor is None or not hasattr(self.supervisor, 'submit')`.
- `return self.supervisor.submit(self.supervisor_context(), body, self.dispatch_external_supervisor)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.supervisor.submit(self.supervisor_context(), body, self.dispatch_external_supervisor)
```


Explicitly raised exceptions:

```python
raise ValueError('External supervisor session is not configured')
```


#### Collaborators and side effects

`ValueError`, `hasattr`, `self.supervisor.submit`, `self.supervisor_context`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `dispatch_external_supervisor`

```python
def dispatch_external_supervisor(self, result)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.stop_event.is_set()`.
- `return self.dispatch_supervisor(result, strict=True)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.dispatch_supervisor(result, strict=True)
```


Explicitly raised exceptions:

```python
raise ValueError('Controller is stopped; decision was not dispatched.')
```


#### Collaborators and side effects

`ValueError`, `self.dispatch_supervisor`, `self.stop_event.is_set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `dispatch_supervisor`

```python
def dispatch_supervisor(self, result, strict=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not result.get('executable')`.
- `action = result.get('action')`
- Protected execution with handlers for Exception.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
planner.accept(result, supervisor_approved=True)
key if key in ready else None
```


Explicitly raised exceptions:

```python
raise ValueError('No cohort runtime connected')
raise ValueError('Code compiler disabled')
raise ValueError('Inactive specialist role')
raise ValueError('Unsupported supervisor action')
raise
```


#### Collaborators and side effects

`SpecialistHarness`, `SpecialistHarness(agent.ROOT).compile`, `ValueError`, `planner.accept`, `planner.restore`, `result.get`, `self.cohort_runtime.queue_reviewed`, `self.scoped_tasks`, `self.set`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `set`

```python
def set(self, **values)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`agent.connect`, `db.execute`, `json.dumps`, `self.state.update`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `start`

```python
def start(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.snapshot()
```


Explicitly raised exceptions:

```python
raise ValueError('Another development controller owns the workspace')
raise
```


#### Collaborators and side effects

`(agent.DB.parent / 'controller.lock').open`, `(agent.ROOT / 'data/research/longitudinal-public-rules.json').exists`, `ValueError`, `agent.DB.parent.mkdir`, `fcntl.flock`, `goal.get`, `msvcrt.locking`, `owner.close`, `owner.fileno`, `owner.flush`, `owner.seek`, `owner.write`, `prepare`, `self.cohort_runtime.queue_reviewed`, `self.cohort_runtime.snapshot`, `self.cohort_runtime.sync`, `self.recover`, `self.scoped_tasks`, `self.set`, `self.snapshot`, `self.stop_event.clear`, `self.thread.is_alive`, `self.thread.start`, `set`, `threading.Thread`, `{'variant_mapping', 'training_data'}.issubset`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `recover`

```python
def recover(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `pending = agent.DB.parent / 'pending-patch.json'`
- Conditional branch: `not pending.exists()`.
- `item = json.loads(pending.read_text(encoding='utf-8'))`
- `allowed = {t['file'] for t in agent.TASKS.values()}`
- Conditional branch: `item['file'] not in allowed`.
- `path = agent.ROOT / item['file']`
- Conditional branch: `path.exists() and agent.digest(path.read_text(encoding='utf-8')) == item['draft_hash']`.
- `agent.update(item['task'], 'tests_failed', report=json.dumps({'finding': 'Recovered interrupted unverified patch; original restored.', 'next_question': 'Can the patch pass the tests on a fresh attempt?'}))`
- `pending.unlink()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

```python
raise ValueError('Interrupted patch is outside current task scope')
raise ValueError('Interrupted patch has concurrent edits; automatic recovery refused')
```


#### Collaborators and side effects

`ValueError`, `agent.TASKS.values`, `agent.digest`, `agent.update`, `bytes.fromhex`, `json.dumps`, `json.loads`, `path.exists`, `path.read_bytes`, `path.read_text`, `path.unlink`, `path.write_bytes`, `pending.exists`, `pending.read_text`, `pending.unlink`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `stop`

```python
def stop(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.stop_event.set()`
- `self.set(status='stopping' if self.thread and self.thread.is_alive() else 'stopped', message='No further patches will be applied. An in-flight provider call may take up to its timeout to return.')`
- `return self.snapshot()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.snapshot()
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.set`, `self.snapshot`, `self.stop_event.set`, `self.thread.is_alive`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `tests`

```python
def tests(self, task)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `folder = agent.DB.parent / ('autotest-' + str(time.time_ns()))`
- `folder.mkdir(parents=True)`
- `log = folder / 'output.txt'`
- Context-managed execution: `log.open('w', encoding='utf-8')`.
- `return (p.returncode == 0, log.read_text(encoding='utf-8', errors='replace')[-10000:])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(False, 'Tests stopped or exceeded 180 seconds.')
(p.returncode == 0, log.read_text(encoding='utf-8', errors='replace')[-10000:])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`folder.mkdir`, `getattr`, `log.open`, `log.read_text`, `p.kill`, `p.poll`, `p.terminate`, `p.wait`, `self.stop_event.wait`, `str`, `subprocess.Popen`, `time.monotonic`, `time.time_ns`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `apply`

```python
def apply(self, task)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self.operation_lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._apply(task)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self._apply`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_apply`

```python
def _apply(self, task)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `r = agent.get(task)`
- `path = agent.ROOT / agent.TASKS[task]['file']`
- Conditional branch: `not r or r['status'] != 'awaiting_review'`.
- `check_source(r['draft'])`
- `old = path.read_bytes() if path.exists() else None`
- `original = path.read_text(encoding='utf-8-sig') if old is not None else ''`
- Conditional branch: `agent.digest(original) != r['base_hash']`.
- Conditional branch: `self.stop_event.is_set()`.
- `backup = agent.DB.parent / ('backup-' + task + '-' + str(time.time_ns()) + '.json')`
- `recovery = {'task': task, 'file': agent.TASKS[task]['file'], 'original_hex': old.hex() if old is not None else '', 'existed': old is not None, 'draft_hash': r['draft_hash']}`
- `backup.write_text(json.dumps(recovery), encoding='utf-8')`
- `pending = agent.DB.parent / 'pending-patch.json'`
- `temp = pending.with_suffix('.tmp')`
- `temp.write_text(json.dumps(recovery), encoding='utf-8')`
- `temp.replace(pending)`
- `self.set(status='testing', task=task, message='Applying screened patch and running immutable tests.')`
- `agent.update(task, 'testing')`
- `path.write_text(r['draft'], encoding='utf-8')`
- `ok = False`
- `report = 'Interrupted before tests completed.'`
- Protected execution with handlers for .

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

```python
raise ValueError('Source changed during delegation')
raise ValueError('Concurrent edit detected; automatic rollback refused')
```


#### Collaborators and side effects

`ValueError`, `agent.digest`, `agent.get`, `agent.update`, `backup.write_text`, `check_source`, `json.dumps`, `old.hex`, `path.exists`, `path.read_bytes`, `path.read_text`, `path.unlink`, `path.write_bytes`, `path.write_text`, `pending.unlink`, `pending.with_suffix`, `self.set`, `self.stop_event.is_set`, `self.tests`, `str`, `temp.replace`, `temp.write_text`, `time.time_ns`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_record_failure`

```python
def _record_failure(self, task, exc)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .compiler import normalize_stage, normalize_error_type, normalize_provider, normalize_finish_reason`
- `stage = normalize_stage(getattr(exc, 'stage', None))`
- `error_type = normalize_error_type(getattr(exc, 'error_type', None))`
- `provider = normalize_provider(getattr(exc, 'provider', None))`
- `finish_reason = normalize_finish_reason(getattr(exc, 'finish_reason', None))`
- `retryable = bool(getattr(exc, 'retryable', False))`
- Conditional branch: `stage != 'unknown' and error_type != 'unknown'`.
- `agent.update(task, 'failed', report=json.dumps(report))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`agent.update`, `bool`, `getattr`, `json.dumps`, `normalize_error_type`, `normalize_finish_reason`, `normalize_provider`, `normalize_stage`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `attempt_task`

```python
def attempt_task(self, task)
```

Decorators: none.

Run one bounded delegation/apply attempt for task; shared by loop and tests.

#### Implementation behavior

- Conditional branch: `task not in agent.TASKS`.
- Conditional branch: `task in self.exhausted`.
- Conditional branch: `self.attempts.get(task, 0) >= 3`.
- Conditional branch: `not self.allow_compiler`.
- Conditional branch: `self.stop_event.is_set()`.
- `self.attempts[task] = self.attempts.get(task, 0) + 1`
- `self.set(status='delegating', task=task, message=agent.TASKS[task]['question'])`
- Protected execution with handlers for Exception.
- Conditional branch: `self.stop_event.is_set()`.
- `status = (agent.get(task) or {}).get('status')`
- Conditional branch: `status == 'verified'`.
- Conditional branch: `self.stop_event.is_set()`.
- Conditional branch: `self.attempts.get(task, 0) >= 3`.
- `return False`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
False
True
```


Explicitly raised exceptions:

```python
raise ValueError('Unknown task')
raise RuntimeError('External compiler disabled')
```


#### Collaborators and side effects

`(agent.get(task) or {}).get`, `RuntimeError`, `ValueError`, `agent.delegate`, `agent.get`, `min`, `self._exhaust`, `self._record_failure`, `self.apply`, `self.attempts.get`, `self.set`, `self.stop_event.is_set`, `time.monotonic`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_exhaust`

```python
def _exhaust(self, task)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.exhausted.add(task)`
- `prior = {}`
- `row = agent.get(task)`
- Conditional branch: `row and row.get('report')`.
- `report = dict(prior)`
- `report['finding'] = 'Attempt cap reached for this controller start.'`
- `report['attempts'] = self.attempts.get(task, 0)`
- `report['retry_exhausted'] = True`
- `report['next_question'] = 'Review the contract and provider failures before a fresh controller start.'`
- `agent.update(task, 'attempts_exhausted', report=json.dumps(report))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`agent.get`, `agent.update`, `dict`, `isinstance`, `json.dumps`, `json.loads`, `row.get`, `self.attempts.get`, `self.exhausted.add`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `loop`

```python
def loop(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Protected execution with handlers for .

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`SpecialistHarness`, `SpecialistHarness(agent.ROOT).register_next_backlog`, `agent.digest`, `agent.get`, `agent.update`, `eligible.items`, `json.dumps`, `p.exists`, `p.read_text`, `planner.accept`, `planner.reassess`, `result.get`, `self.attempt_task`, `self.cohort_runtime.tick`, `self.dispatch_supervisor`, `self.owner.close`, `self.retry_after.get`, `self.scoped_tasks`, `self.set`, `self.signatures.get`, `self.stop_event.is_set`, `self.stop_event.wait`, `self.supervisor.assess`, `self.supervisor_context`, `self.tests`, `sorted`, `time.monotonic`, `tuple`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Controller"]
  C --> M0["__init__"]
  C --> M1["snapshot"]
  C --> M2["scoped_tasks"]
  C --> M3["supervisor_context"]
  C --> M4["supervisor_assessment"]
  M4 --> M3
  C --> M5["submit_supervisor_decision"]
  M5 --> M3
  C --> M6["dispatch_external_supervisor"]
  M6 --> M7
  C --> M7["dispatch_supervisor"]
  M7 --> M2
  M7 --> M8
  C --> M8["set"]
  C --> M9["start"]
  M9 --> M10
  M9 --> M2
  M9 --> M8
  M9 --> M1
  C --> M10["recover"]
  C --> M11["stop"]
  M11 --> M8
  M11 --> M1
  C --> M12["tests"]
  C --> M13["apply"]
  M13 --> M14
  C --> M14["_apply"]
  M14 --> M8
  M14 --> M12
  C --> M15["_record_failure"]
  C --> M16["attempt_task"]
  M16 --> M17
  M16 --> M15
  M16 --> M13
  M16 --> M8
  C --> M17["_exhaust"]
  C --> M18["loop"]
  M18 --> M16
  M18 --> M7
  M18 --> M2
  M18 --> M8
  M18 --> M3
  M18 --> M12
```
