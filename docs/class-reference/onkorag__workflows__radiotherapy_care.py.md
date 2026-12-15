# onkorag\workflows\radiotherapy_care.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\workflows\radiotherapy_care.py](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/radiotherapy_care.py)
Source SHA-256: `af8844de5e4518f33962df1fb018c2ec3af59146821a50b4d76f2fe6d752f296`

## Module documentation

ST-triggered research segmentation, planning and whole-grid uncertainty.

## RTCare

Defined at [onkorag\workflows\radiotherapy_care.py:27](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/radiotherapy_care.py:27).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, cfg, offline=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cfg, self.offline, self.cache = (cfg, offline, {})`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `apply`

```python
def apply(self, plan, patient_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `plan.status != 'draft' or not any(('ST' in o.therapy.split('+') for o in plan.options))`.
- Conditional branch: `self.offline`.
- Conditional branch: `not self.cfg.rt_care.inputs_file`.
- Protected execution with handlers for (ValueError, TypeError, KeyError, OSError, ProviderError, EgressBlocked).

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'not_indicated', 'clinical_release': False}
{'status': 'offline_skipped', 'clinical_release': False}
{'status': 'blocked_missing_rt_inputs', 'clinical_release': False}
{'status': 'blocked_missing_patient_rt_inputs', 'clinical_release': False}
deepcopy(self.cache[key])
{'status': 'blocked_rt_validation_or_service_error', 'clinical_release': False, 'message': 'RT inputs, endpoint results or dose calibration failed validation; inspect the configured research inputs/services.'}
```


Explicitly raised exceptions:

```python
raise ValueError('RT manifest must map Patient IDs to RT inputs')
```


#### Collaborators and side effects

`Path`, `Path(self.cfg.rt_care.dose_calibration_file).read_text`, `Path(self.cfg.rt_care.inputs_file).read_text`, `ValueError`, `any`, `deepcopy`, `digest`, `isinstance`, `json.loads`, `o.therapy.split`, `self.cfg.radiotherapy.items`, `self.run`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, row)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `planning = deepcopy(row['planning'])`
- `text(row['donor_id'])`
- `pipe = RadiotherapyPipeline(self.cfg)`
- Iteration: `stage` over `('segmentation', 'planning', 'dose', 'verification')`.
- `pipeline_id = dose_pipeline_id(self.cfg, planning)`
- `calibrated = DoseConformal.load(self.cfg.rt_care.dose_calibration_file, pipeline_id, self.cfg.rt_care.alpha_dose) if self.cfg.rt_care.dose_calibration_file else None`
- Conditional branch: `calibrated and (row['donor_id'] in calibrated.donors or row['donor_id'] in calibrated.training)`.
- `segmentation, seg_trace = pipe.client('segmentation').call({'ct': planning['ct'], 'frame_id': planning['frame_id'], 'structures': sorted({m['structure'] for m in planning['metrics']} | {planning['prescription']['target']})})`
- Conditional branch: `set(segmentation) != {'structures', 'frame_id', 'ct_sha256', 'labels'}`.
- `asset(segmentation['structures'])`
- `expected = {m['structure'] for m in planning['metrics']} | {planning['prescription']['target']}`
- Conditional branch: `segmentation['ct_sha256'] != planning['ct']['sha256'] or segmentation['frame_id'] != planning['frame_id'] or (not isinstance(segmentation['labels'], list)) or (set(segmentation['labels']) != expected)`.
- `approval = row.get('contour_approval', {})`
- `reviewed = approval.get('sha256') == segmentation['structures']['sha256'] and isinstance(approval.get('review_id'), str) and bool(approval['review_id'].strip())`
- `planning['structures'] = segmentation['structures']`
- `planning['contour_review_id'] = approval['review_id'] if reviewed else 'PENDING_RESEARCH_CONTOUR_REVIEW'`
- `result = pipe.plan(planning, voxelwise=True)`
- `predicted = result['calculations']['dose']['grid']`
- `reference = result['calculations']['verification']['grid']`
- Iteration: `grid` over `(predicted, reference)`.
- Conditional branch: `set(row['geometry']) != set(predicted) - {'values'}`.
- `discrepancy = paired_error(predicted, reference)`
- `dose_cp = calibrated.interval(predicted, row['donor_id']) if calibrated else {'status': 'uncalibrated', 'physical_correctness_established': False, 'optimality_established': False}`
- `result.update(segmentation=segmentation, segmentation_reviewed=reviewed, pipeline_id=pipeline_id)`
- `result['provenance']['segmentation'] = seg_trace`
- `result['uncertainty']['dose_conformal'] = dose_cp`
- `result['uncertainty']['maximum_engine_discrepancy_gy'] = discrepancy`
- `radius = dose_cp.get('radius_gy')`
- `result['uncertainty']['verification_grid_inside_interval'] = discrepancy <= radius if radius is not None else None`
- Conditional branch: `result['status'] == 'research_draft_flagged' or discrepancy > planning['comparison_tolerance_gy']`.
- `result['optimality_established'] = False`
- `return result`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

```python
raise ValueError('Inference donor overlaps dose calibration/training')
raise ProviderError('Invalid segmentation response')
raise ProviderError('Segmentation geometry, CT identity or structures mismatch')
raise ValueError('Dose grid disagrees with supplied CT geometry')
raise ValueError('Supply complete expected CT-grid geometry')
```


#### Collaborators and side effects

`DoseConformal.load`, `ProviderError`, `RadiotherapyPipeline`, `ValueError`, `any`, `approval.get`, `approval['review_id'].strip`, `asset`, `bool`, `calibrated.interval`, `deepcopy`, `dose_cp.get`, `dose_pipeline_id`, `grid_array`, `isinstance`, `paired_error`, `pipe.client`, `pipe.client('segmentation').call`, `pipe.plan`, `result.update`, `row.get`, `row['geometry'].items`, `set`, `sorted`, `text`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RTCare"]
  C --> M0["__init__"]
  C --> M1["apply"]
  M1 --> M2
  C --> M2["run"]
```
