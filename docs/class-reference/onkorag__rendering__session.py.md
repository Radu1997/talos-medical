# onkorag\rendering\session.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\rendering\session.py](C:/Users/radur/Desktop/onkorag/src/onkorag/rendering/session.py)
Source SHA-256: `1a7388b1453060dbf3f1538e16c1f83e7d8b330984f92ff04f788cb52075445e`

## Module documentation

On-demand 3D render sessions with automatic GPU lifecycle.

A session is created when a specimen is selected, owns a render backend (local
CPU or an ephemeral Vultr GPU runtime), and is torn down when the viewer closes
or the idle timeout expires. The manager never leaves an instance running.

## RenderSessionError

Defined at [onkorag\rendering\session.py:27](C:/Users/radur/Desktop/onkorag/src/onkorag/rendering/session.py:27).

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
  C["RenderSessionError"]
```

## RenderBackend

Defined at [onkorag\rendering\session.py:31](C:/Users/radur/Desktop/onkorag/src/onkorag/rendering/session.py:31).

### Class documentation

Backend contract: start, frame, shutdown.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'base'
device = 'unknown'
```


Instance attributes assigned directly in this class: none detected.

### Method `start`

```python
def start(self, specimen_id, artifact_path)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `raise NotImplementedError`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise NotImplementedError
```


#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `frame`

```python
def frame(self, **params)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `raise NotImplementedError`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise NotImplementedError
```


#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `shutdown`

```python
def shutdown(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `raise NotImplementedError`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise NotImplementedError
```


#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RenderBackend"]
  C --> M0["start"]
  C --> M1["frame"]
  C --> M2["shutdown"]
```

## LocalVolumeBackend

Defined at [onkorag\rendering\session.py:47](C:/Users/radur/Desktop/onkorag/src/onkorag/rendering/session.py:47).

### Class documentation

CPU volume renderer over the tissue-3d artifacts.

Inheritance: `RenderBackend`.
Decorators: none.
Directly declared methods: 6. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'local'
device = 'cpu'
```


Instance attributes assigned directly in this class: `self._step`, `self._volumes`, `self.artifacts_root`.

### Method `__init__`

```python
def __init__(self, artifacts_root)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.artifacts_root = Path(artifacts_root)`
- `self._volumes = {}`
- `self._step = None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_load`

```python
def _load(self, specimen_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `root = self.artifacts_root`
- `steps = root / ('segmentation-%s-steps.npz' % specimen_id)`
- `single = root / ('segmentation-%s.npz' % specimen_id)`
- Conditional branch: `steps.is_file()`.
- Conditional branch: `single.is_file()`.
- `raise RenderSessionError('specimen artifact not found: ' + specimen_id)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

```python
raise RenderSessionError('specimen artifact not found: ' + specimen_id)
```


#### Collaborators and side effects

`RenderSessionError`, `np.load`, `single.is_file`, `sorted`, `steps.is_file`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `start`

```python
def start(self, specimen_id, artifact_path)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self._load(specimen_id)`
- Conditional branch: `not self._volumes`.
- `return {'device': self.device, 'transport': 'local'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'device': self.device, 'transport': 'local'}
```


Explicitly raised exceptions:

```python
raise RenderSessionError('specimen volume is empty')
```


#### Collaborators and side effects

`RenderSessionError`, `self._load`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_classes`

```python
def _classes(self, step)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `step is None`.
- `key = 'step%s' % step if 'step%s' % step in self._volumes else step`
- Conditional branch: `key not in self._volumes`.
- `return self._volumes[key]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._volumes[self._step]
self._volumes[key]
```


Explicitly raised exceptions:

```python
raise RenderSessionError('step not available: ' + str(step))
```


#### Collaborators and side effects

`RenderSessionError`, `str`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `frame`

```python
def frame(self, step=None, yaw=0.72, pitch=0.34, hidden=(), mode='volume', position=32, width=560, height=420)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `classes = self._classes(step)`
- `hidden = {int(value) for value in hidden or ()}`
- Conditional branch: `mode == 'section'`.
- `from onkorag.imaging.volume_render import render_volume_png`
- `return render_volume_png(classes, yaw=float(yaw), pitch=float(pitch), hidden=hidden, width=int(width), height=int(height), steps=44)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
buffer.getvalue()
render_volume_png(classes, yaw=float(yaw), pitch=float(pitch), hidden=hidden, width=int(width), height=int(height), steps=44)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`buffer.getvalue`, `float`, `image.save`, `int`, `io.BytesIO`, `render_section`, `render_volume_png`, `self._classes`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `shutdown`

```python
def shutdown(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self._volumes = {}`
- `self._step = None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["LocalVolumeBackend"]
  C --> M0["__init__"]
  C --> M1["_load"]
  C --> M2["start"]
  M2 --> M1
  C --> M3["_classes"]
  C --> M4["frame"]
  M4 --> M3
  C --> M5["shutdown"]
```

## RenderSessionManager

Defined at [onkorag\rendering\session.py:110](C:/Users/radur/Desktop/onkorag/src/onkorag/rendering/session.py:110).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 12. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._lock`, `self._reaper`, `self._sessions`, `self._stop`, `self.artifacts_root`, `self.backend_factory`, `self.clock`, `self.ttl_seconds`.

### Method `__init__`

```python
def __init__(self, artifacts_root, backend_factory, ttl_seconds=DEFAULT_TTL_SECONDS, clock=time.time)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.artifacts_root = Path(artifacts_root)`
- `self.backend_factory = backend_factory`
- `self.ttl_seconds = int(ttl_seconds)`
- Conditional branch: `self.ttl_seconds < 30`.
- `self.clock = clock`
- `self._sessions = {}`
- `self._lock = threading.RLock()`
- `self._stop = threading.Event()`
- `self._reaper = threading.Thread(target=self._reap_loop, name='render-reaper', daemon=True)`
- `self._reaper.start()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('ttl_seconds must be at least 30')
```


#### Collaborators and side effects

`Path`, `ValueError`, `int`, `self._reaper.start`, `threading.Event`, `threading.RLock`, `threading.Thread`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_public`

```python
def _public(session)
```

Decorators: `staticmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return {key: value for key, value in session.items() if key != 'backend'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{key: value for key, value in session.items() if key != 'backend'}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`session.items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `start`

```python
def start(self, specimen_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `specimen = _safe_specimen(specimen_id)`
- Context-managed execution: `self._lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._public(session)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_safe_specimen`, `self._public`, `self._sessions.values`, `self.clock`, `thread.start`, `threading.Thread`, `uuid.uuid4`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `get`

```python
def get(self, session_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self._reap()`
- Context-managed execution: `self._lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._public(session)
```


Explicitly raised exceptions:

```python
raise RenderSessionError('unknown render session')
```


#### Collaborators and side effects

`RenderSessionError`, `self._public`, `self._reap`, `self._sessions.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `frame`

```python
def frame(self, session_id, **params)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self._reap()`
- Context-managed execution: `self._lock`.
- `return backend.frame(**params)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
backend.frame(**params)
```


Explicitly raised exceptions:

```python
raise RenderSessionError('unknown render session')
raise RenderSessionError('session is not ready: ' + session['state'])
```


#### Collaborators and side effects

`RenderSessionError`, `backend.frame`, `self._reap`, `self._sessions.get`, `self.clock`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `close`

```python
def close(self, session_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self._lock`.
- `error = None`
- Conditional branch: `backend is not None`.
- Context-managed execution: `self._lock`.
- `return {'id': session_id, 'state': session['state'], 'error': error}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'id': session_id, 'state': 'closed', 'already_closed': True}
{'id': session_id, 'state': session['state'], 'already_closed': True}
{'id': session_id, 'state': session['state'], 'error': error}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`backend.shutdown`, `self._sessions.get`, `str`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `close_all`

```python
def close_all(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self._stop.set()`
- Context-managed execution: `self._lock`.
- Iteration: `session_id` over `ids`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`list`, `self._stop.set`, `self.close`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `snapshot`

```python
def snapshot(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self._lock`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
[self._public(session) for session in self._sessions.values()]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self._public`, `self._sessions.values`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_provision`

```python
def _provision(self, session_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self._lock`.
- `backend = None`
- Protected execution with handlers for Exception.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`backend.shutdown`, `backend.start`, `getattr`, `info.get`, `self._artifact_path`, `self.backend_factory`, `self.clock`, `str`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_artifact_path`

```python
def _artifact_path(self, specimen)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `root = self.artifacts_root`
- Iteration: `name` over `('segmentation-%s-steps.npz' % specimen, 'segmentation-%s.npz' % specimen)`.
- `raise RenderSessionError('specimen artifact not found: ' + specimen)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
path
```


Explicitly raised exceptions:

```python
raise RenderSessionError('specimen artifact not found: ' + specimen)
```


#### Collaborators and side effects

`RenderSessionError`, `path.is_file`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_reap`

```python
def _reap(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `now = self.clock()`
- Context-managed execution: `self._lock`.
- Iteration: `session_id` over `expired`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self._sessions.values`, `self.clock`, `self.close`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_reap_loop`

```python
def _reap_loop(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Repeated execution while `not self._stop.wait(30.0)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self._reap`, `self._stop.wait`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RenderSessionManager"]
  C --> M0["__init__"]
  C --> M1["_public"]
  C --> M2["start"]
  M2 --> M1
  C --> M3["get"]
  M3 --> M1
  M3 --> M10
  C --> M4["frame"]
  M4 --> M10
  C --> M5["close"]
  C --> M6["close_all"]
  M6 --> M5
  C --> M7["snapshot"]
  M7 --> M1
  C --> M8["_provision"]
  M8 --> M9
  C --> M9["_artifact_path"]
  C --> M10["_reap"]
  M10 --> M5
  C --> M11["_reap_loop"]
  M11 --> M10
```
