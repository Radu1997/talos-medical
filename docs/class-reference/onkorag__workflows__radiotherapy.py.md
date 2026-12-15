# onkorag\workflows\radiotherapy.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\workflows\radiotherapy.py](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/radiotherapy.py)
Source SHA-256: `1154bb22569d66013a43c171e0b9af1d9bfa0d23521d275c64c90ed29869b4c5`

## Module documentation

Research-only RT service orchestration. No device control or clinical plan export.

Services resolve pre-staged immutable asset IDs. They must implement onkorag.rt/v1;
these routes are not claimed to be native APIs of any public model repository.

## RTClient

Defined at [onkorag\workflows\radiotherapy.py:50](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/radiotherapy.py:50).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, cfg, stage, egress)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not cfg.enabled`.
- Iteration: `value` over `(cfg.endpoint, cfg.model, cfg.revision)`.
- `number(cfg.timeout, True)`
- `egress.check(cfg.endpoint)`
- `self.cfg, self.stage, self.egress = (replace(cfg), stage, egress)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError(f'Enable radiotherapy.{stage} only after deploying its service')
```


#### Collaborators and side effects

`ValueError`, `egress.check`, `number`, `replace`, `text`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `call`

```python
def call(self, inputs)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `request = {'schema_version': 'onkorag.rt/v1', 'stage': self.stage, 'research_only': True, 'model': self.cfg.model, 'revision': self.cfg.revision, 'inputs': inputs}`
- `request['input_hash'] = digest(request)`
- Protected execution with handlers for ProviderError.
- `expected = {k: request[k] for k in ('schema_version', 'stage', 'model', 'revision', 'input_hash')}`
- Conditional branch: `not isinstance(response, dict) or any((response.get(k) != v for k, v in expected.items())) or response.get('status') != 'ok' or (not isinstance(response.get('result'), dict))`.
- `return (response['result'], expected)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(response['result'], expected)
```


Explicitly raised exceptions:

```python
raise ProviderError(f'RT {self.stage}: {exc}') from None
raise ProviderError(f'Invalid RT {self.stage} response or provenance')
```


#### Collaborators and side effects

`ProviderError`, `any`, `digest`, `expected.items`, `isinstance`, `post_json`, `response.get`, `self.cfg.token`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RTClient"]
  C --> M0["__init__"]
  C --> M1["call"]
```

## RadiotherapyPipeline

Defined at [onkorag\workflows\radiotherapy.py:75](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/radiotherapy.py:75).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.cfg`, `self.egress`.

### Method `__init__`

```python
def __init__(self, cfg)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cfg = cfg`
- `self.egress = EgressPolicy(cfg.privacy.egress_allowlist)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`EgressPolicy`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `client`

```python
def client(self, stage)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `stage not in self.cfg.radiotherapy`.
- `return RTClient(self.cfg.radiotherapy[stage], stage, self.egress)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
RTClient(self.cfg.radiotherapy[stage], stage, self.egress)
```


Explicitly raised exceptions:

```python
raise ValueError(f'Configure radiotherapy.{stage}')
```


#### Collaborators and side effects

`RTClient`, `ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `plan`

```python
def plan(self, case, *, voxelwise=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `case = deepcopy(case)`
- `validate_plan(case)`
- `clients = {s: self.client(s) for s in ('planning', 'dose', 'verification')}`
- `a, b = (clients['dose'].cfg, clients['verification'].cfg)`
- Conditional branch: `a.endpoint == b.endpoint or a.model == b.model`.
- `proposed, provenance = clients['planning'].call(case)`
- `fields(proposed, {'plan', 'prescription_hash', 'frame_id', 'machine_id', 'beam_model_sha256'})`
- `asset(proposed['plan'])`
- Conditional branch: `proposed['prescription_hash'] != digest(case['prescription']) or proposed['frame_id'] != case['frame_id'] or proposed['machine_id'] != case['machine_id'] or (proposed['beam_model_sha256'] != case['beam_model']['sha256'])`.
- `inputs = {**case, 'plan': proposed['plan']}`
- Conditional branch: `voxelwise`.
- `results, trace = ({}, {'planning': provenance})`
- Iteration: `stage` over `('dose', 'verification')`.
- `checks = []`
- Iteration: `metric` over `case['metrics']`.
- `passed = all((c['objectives_met'] and c['comparison_within_supplied_tolerance'] for c in checks))`
- `return {'status': 'research_draft_pending_qa' if passed else 'research_draft_flagged', 'clinical_release': False, 'device_control': False, 'prescription': case['prescription'], 'plan': proposed['plan'], 'calculations': results, 'checks': checks, 'provenance': trace, 'required_review': ['radiation_oncologist', 'medical_physicist', 'commissioned_TPS_and_patient_specific_QA'], 'uncertainty': {'dose_coverage_established': False, 'machine_calibration_established': False, 'note': 'Scalar metric agreement is not voxel-level dose validation or clinical approval. Claim conformal coverage does not cover physical dose.'}}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'research_draft_pending_qa' if passed else 'research_draft_flagged', 'clinical_release': False, 'device_control': False, 'prescription': case['prescription'], 'plan': proposed['plan'], 'calculations': results, 'checks': checks, 'provenance': trace, 'required_review': ['radiation_oncologist', 'medical_physicist', 'commissioned_TPS_and_patient_specific_QA'], 'uncertainty': {'dose_coverage_established': False, 'machine_calibration_established': False, 'note': 'Scalar metric agreement is not voxel-level dose validation or clinical approval. Claim conformal coverage does not cover physical dose.'}}
```


Explicitly raised exceptions:

```python
raise ValueError('Dose verification requires a separately configured independent engine')
raise ProviderError('Planning service changed prescription or geometry/machine context')
raise ProviderError('Dose result has inconsistent units, geometry or plan/machine identity')
raise ProviderError('Dose result is missing required structure metrics')
```


#### Collaborators and side effects

`ProviderError`, `ValueError`, `abs`, `all`, `asset`, `checks.append`, `clients['planning'].call`, `clients[stage].call`, `deepcopy`, `digest`, `fields`, `isinstance`, `metrics.values`, `number`, `self.client`, `set`, `validate_plan`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `calibration`

```python
def calibration(self, measurement)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `measurement = deepcopy(measurement)`
- `fields(measurement, {'machine_id', 'beam_model', 'measurement_record', 'dosimeter_certificate', 'protocol_id', 'conditions_id', 'measured_at', 'operator_review_id', 'points', 'tolerance_percent'})`
- Iteration: `key` over `('machine_id', 'protocol_id', 'conditions_id', 'measured_at', 'operator_review_id')`.
- Iteration: `key` over `('beam_model', 'measurement_record', 'dosimeter_certificate')`.
- `number(measurement['tolerance_percent'], True)`
- Conditional branch: `not isinstance(measurement['points'], list) or not measurement['points']`.
- `comparisons, ids = ([], [])`
- Iteration: `p` over `measurement['points']`.
- Conditional branch: `len(ids) != len(set(ids))`.
- `analysis, provenance = self.client('calibration').call(measurement)`
- `fields(analysis, {'machine_id', 'measurement_sha256', 'anomaly_scores'})`
- Conditional branch: `analysis['machine_id'] != measurement['machine_id'] or analysis['measurement_sha256'] != measurement['measurement_record']['sha256']`.
- `scores = analysis['anomaly_scores']`
- Conditional branch: `not isinstance(scores, dict) or set(scores) != set(ids)`.
- Iteration: `score` over `scores.values()`.
- `return {'status': 'measurement_analysis_pending_physicist_review', 'clinical_release': False, 'device_control': False, 'machine_calibration_established': False, 'comparisons': comparisons, 'model_analysis': analysis, 'provenance': provenance, 'uncertainty': {'measurement_standard_uncertainties_gy': {p['id']: p['standard_uncertainty_gy'] for p in measurement['points']}, 'anomaly_scores_are_calibrated_probabilities': False, 'note': 'Requires independent physical verification; no correction factors or device commands are generated.'}}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'measurement_analysis_pending_physicist_review', 'clinical_release': False, 'device_control': False, 'machine_calibration_established': False, 'comparisons': comparisons, 'model_analysis': analysis, 'provenance': provenance, 'uncertainty': {'measurement_standard_uncertainties_gy': {p['id']: p['standard_uncertainty_gy'] for p in measurement['points']}, 'anomaly_scores_are_calibrated_probabilities': False, 'note': 'Requires independent physical verification; no correction factors or device commands are generated.'}}
```


Explicitly raised exceptions:

```python
raise ValueError('Physical measurement points are required')
raise ValueError('Measurement IDs must be unique')
raise ProviderError('Calibration analysis has mismatched measurement provenance')
raise ProviderError('Calibration analysis must cover every measured point')
raise ProviderError('Anomaly score must be between zero and one')
```


#### Collaborators and side effects

`ProviderError`, `ValueError`, `abs`, `asset`, `comparisons.append`, `deepcopy`, `fields`, `ids.append`, `isinstance`, `len`, `number`, `scores.values`, `self.client`, `self.client('calibration').call`, `set`, `text`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RadiotherapyPipeline"]
  C --> M0["__init__"]
  C --> M1["client"]
  C --> M2["plan"]
  M2 --> M1
  C --> M3["calibration"]
  M3 --> M1
```
