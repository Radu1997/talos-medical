# onkorag\integrations\vultr_boltz_lifecycle.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\integrations\vultr_boltz_lifecycle.py](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/vultr_boltz_lifecycle.py)
Source SHA-256: `70b056a2b0991bb2013cbef2be7d84e467a7d507bc886e1fd61d4a822c98e290`

## Module documentation

Create an ephemeral Vultr GPU runtime for a bounded Boltz workload.

## Runtime

Defined at [onkorag\integrations\vultr_boltz_lifecycle.py:52](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/vultr_boltz_lifecycle.py:52).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
host: str
port: int
user: str
password: str
host_key_pin: str
instance_id: str | None = None
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Runtime"]
```

## VultrAPI

Defined at [onkorag\integrations\vultr_boltz_lifecycle.py:61](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/vultr_boltz_lifecycle.py:61).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 6. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.headers`, `self.session`.

### Method `__init__`

```python
def __init__(self, api_key, session=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.session = session or requests.Session()`
- `self.headers = {'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`requests.Session`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `request`

```python
def request(self, method, path, body=None, expected=(200,))
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `response = self.session.request(method, API_ROOT + path, headers=self.headers, json=body, timeout=(10, 60), allow_redirects=False)`
- Conditional branch: `response.status_code not in expected`.
- `return response.json() if response.content else None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
response.json() if response.content else None
```


Explicitly raised exceptions:

```python
raise RuntimeError(f'Vultr API {method} {path} failed with HTTP {response.status_code}: {response.text[:500]}')
```


#### Collaborators and side effects

`RuntimeError`, `response.json`, `self.session.request`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `list_instances`

```python
def list_instances(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.request('GET', '/instances?per_page=500')['instances']`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.request('GET', '/instances?per_page=500')['instances']
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.request`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `get_instance`

```python
def get_instance(self, instance_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.request('GET', '/instances/' + instance_id)['instance']`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.request('GET', '/instances/' + instance_id)['instance']
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.request`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `create_instance`

```python
def create_instance(self, body)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.request('POST', '/instances', body, expected=(201, 202))['instance']`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.request('POST', '/instances', body, expected=(201, 202))['instance']
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.request`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `delete_instance`

```python
def delete_instance(self, instance_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.request('DELETE', '/instances/' + instance_id, expected=(204,))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.request`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["VultrAPI"]
  C --> M0["__init__"]
  C --> M1["request"]
  C --> M2["list_instances"]
  M2 --> M1
  C --> M3["get_instance"]
  M3 --> M1
  C --> M4["create_instance"]
  M4 --> M1
  C --> M5["delete_instance"]
  M5 --> M1
```

## LifecycleManager

Defined at [onkorag\integrations\vultr_boltz_lifecycle.py:253](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/vultr_boltz_lifecycle.py:253).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.condition`, `self.identity`, `self.leases`, `self.runtime`, `self.transition`.

### Method `__init__`

```python
def __init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.condition = threading.Condition()`
- `self.runtime = None`
- `self.identity = None`
- `self.leases = 0`
- `self.transition = False`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`threading.Condition`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_provision`

```python
def _provision(self, cfg)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `api = VultrAPI(cfg['api_key'])`
- `region, plan, image = _instance_spec(cfg, api)`
- `nonce_tag = 'onkorag-boltz-run-' + uuid.uuid4().hex[:12]`
- `label = nonce_tag`
- `body = {'region': region, 'plan': plan, **image, 'label': label, 'hostname': label, 'tags': [OWNER_TAG, nonce_tag], 'activation_email': False, 'backups': 'disabled', 'user_scheme': 'root'}`
- `instance = api.create_instance(body)`
- `identity = {'instance_id': instance['id'], 'label': label, 'nonce_tag': nonce_tag, 'phase': 'provisioning', 'created_at': time.time()}`
- `_write_state(cfg, identity)`
- Protected execution with handlers for Exception.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(runtime, identity)
```


Explicitly raised exceptions:

```python
raise RuntimeError('Timed out provisioning the Vultr GPU instance')
raise
```


#### Collaborators and side effects

`RuntimeError`, `VultrAPI`, `_instance_spec`, `_prepare_runtime`, `_write_state`, `api.create_instance`, `api.get_instance`, `current.get`, `identity.update`, `instance.get`, `self._destroy`, `time.monotonic`, `time.sleep`, `time.time`, `uuid.uuid4`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_destroy`

```python
def _destroy(self, cfg, api, identity, suppress=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Protected execution with handlers for Exception.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise RuntimeError('Refusing to delete a Vultr instance not owned by this lifecycle run')
raise
```


#### Collaborators and side effects

`RuntimeError`, `_owned`, `_write_state`, `api.delete_instance`, `api.get_instance`, `time.time`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `lease`

```python
def lease(self, config_path, overrides=None)
```

Decorators: `contextlib.contextmanager`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cfg = load_config(config_path)`
- Conditional branch: `overrides is not None`.
- Conditional branch: `not cfg['auto_provision']`.
- `creator = False`
- Context-managed execution: `self.condition`.
- Conditional branch: `creator`.
- Protected execution with handlers for .

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

```python
raise ValueError('lease overrides must be a dict')
raise ValueError('unsupported lease override: ' + ', '.join(unknown))
raise
```


#### Collaborators and side effects

`', '.join`, `Runtime`, `ValueError`, `VultrAPI`, `_required_text`, `cfg.get`, `cfg.update`, `isinstance`, `load_config`, `self._destroy`, `self._provision`, `self.condition.notify_all`, `self.condition.wait`, `set`, `sorted`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `close`

```python
def close(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["LifecycleManager"]
  C --> M0["__init__"]
  C --> M1["_provision"]
  M1 --> M2
  C --> M2["_destroy"]
  C --> M3["lease"]
  M3 --> M2
  M3 --> M1
  C --> M4["close"]
```
