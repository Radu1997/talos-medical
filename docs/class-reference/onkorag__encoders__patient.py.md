# onkorag\encoders\patient.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\encoders\patient.py](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/patient.py)
Source SHA-256: `ebdf8dae53b04e71a00602f0494f816dba85f9542eef3376124ca4defe0518e9`

## Module documentation

Upstream patient feature encoders for genomic, protein and volume inference endpoints.

This is an onkorag endpoint contract, not a native AlphaGenome or HF serverless API.
The endpoint owns model-specific preprocessing and inference; revisions are pinned.

## PatientEncoderAdapter

Defined at [onkorag\encoders\patient.py:100](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/patient.py:100).

### Class documentation

Synchronous, cached dedicated-endpoint client. Failures never become missing data.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._cache`.

### Method `__init__`

```python
def __init__(self, modality, cfg: PatientEncoderCfg, egress)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `modality not in TASKS`.
- Conditional branch: `type(cfg.dimensions) is not int or cfg.dimensions < 1 or (not all((_text(x) for x in (cfg.endpoint, cfg.model, cfg.revision, cfg.preprocessing_version)))) or (not np.isfinite(cfg.timeout)) or (cfg.timeout <= 0)`.
- `parsed = urlparse(cfg.endpoint)`
- `egress.check(cfg.endpoint)`
- Conditional branch: `parsed.scheme not in {'http', 'https'} or parsed.username or parsed.password or parsed.query or parsed.fragment or (parsed.scheme != 'https' and parsed.hostname not in {'localhost', '127.0.0.1'})`.
- `self.cfg, self.modality, self.egress = (replace(cfg), modality, egress)`
- `self._cache = {}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Unsupported patient encoder modality')
raise ValueError('Patient encoder endpoints require model, revision, preprocessing_version, dimensions and timeout')
raise ValueError('Patient encoder endpoint must use HTTPS without credentials/query/fragment')
```


#### Collaborators and side effects

`ValueError`, `_text`, `all`, `egress.check`, `np.isfinite`, `replace`, `type`, `urlparse`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `infer`

```python
def infer(self, inputs, *, asset_root='.')
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `normalized = validate_inputs(self.modality, inputs, asset_root)`
- `request = {'schema_version': 'foundation/v1', 'task': TASKS[self.modality], 'model': self.cfg.model, 'revision': self.cfg.revision, 'preprocessing_version': self.cfg.preprocessing_version, 'dimensions': self.cfg.dimensions, 'inputs': normalized}`
- `fingerprint = hashlib.sha256(json.dumps(request, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()`
- Conditional branch: `fingerprint in self._cache`.
- `request['input_hash'] = fingerprint`
- Protected execution with handlers for ProviderError.
- Protected execution with handlers for (TypeError, ValueError, KeyError, AttributeError).
- `result = {key: request[key] for key in ('schema_version', 'task', 'model', 'revision', 'preprocessing_version', 'input_hash')}`
- `result.update(status='ok', request_id=data['request_id'], features=vector.tolist(), quality_checks={'passed': True})`
- `self._cache[fingerprint] = result`
- `return deepcopy(result)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
deepcopy(self._cache[fingerprint])
deepcopy(result)
```


Explicitly raised exceptions:

```python
raise ProviderError(f'{self.modality} patient encoder endpoint: {exc}') from None
raise ValueError()
raise ProviderError(f'{self.modality} endpoint returned invalid features, provenance or quality checks') from None
```


#### Collaborators and side effects

`ProviderError`, `ValueError`, `_text`, `data.get`, `data.get('quality_checks', {}).get`, `deepcopy`, `hashlib.sha256`, `hashlib.sha256(json.dumps(request, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest`, `isinstance`, `json.dumps`, `json.dumps(request, sort_keys=True, separators=(',', ':'), allow_nan=False).encode`, `np.asarray`, `np.isfinite`, `np.isfinite(vector).all`, `post_json`, `result.update`, `self.cfg.token`, `validate_inputs`, `vector.tolist`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PatientEncoderAdapter"]
  C --> M0["__init__"]
  C --> M1["infer"]
```

## PatientEncoder

Defined at [onkorag\encoders\patient.py:162](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/patient.py:162).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `ModalityEncoder`.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.asset_root`, `self.results`.

### Method `__init__`

```python
def __init__(self, adapter, inputs_by_case, asset_root)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.adapter, self.inputs = (adapter, deepcopy(inputs_by_case))`
- `self.asset_root = asset_root`
- `self.name, self.dim = ('foundation_' + adapter.modality, adapter.cfg.dimensions)`
- `self.results = {}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`deepcopy`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `available`

```python
def available(self, case)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return case.pseudonym in self.inputs`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
case.pseudonym in self.inputs
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_encode`

```python
def _encode(self, case)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `result = self.adapter.infer(self.inputs[case.pseudonym], asset_root=self.asset_root)`
- `self.results[case.pseudonym] = result`
- `return np.array(result['features'])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.array(result['features'])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.array`, `self.adapter.infer`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `report`

```python
def report(self, pseudonym)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return deepcopy(self.results.get(pseudonym, {'status': 'missing_input', 'model': self.adapter.cfg.model, 'revision': self.adapter.cfg.revision}))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
deepcopy(self.results.get(pseudonym, {'status': 'missing_input', 'model': self.adapter.cfg.model, 'revision': self.adapter.cfg.revision}))
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`deepcopy`, `self.results.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PatientEncoder"]
  C --> M0["__init__"]
  C --> M1["available"]
  C --> M2["_encode"]
  C --> M3["report"]
```
