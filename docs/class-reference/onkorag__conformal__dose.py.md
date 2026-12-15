# onkorag\conformal\dose.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\conformal\dose.py](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/dose.py)
Source SHA-256: `2a2273aba1a6a9b8fa65948df3e5b331e52542977666e7cc4fcdfafc571abe38`

## Module documentation

Patient-level simultaneous whole-grid split-conformal dose intervals.

References must come from an independently validated measurement/physics workflow.
Intervals bound reference-grid error under exchangeability; they do not establish
optimality, deliverability, physical truth or absence of hallucination.

## DoseConformal

Defined at [onkorag\conformal\dose.py:47](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/dose.py:47).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.training`.

### Method `__init__`

```python
def __init__(self, alpha=0.1)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not 0 < alpha < 1`.
- `self.alpha, self.q, self.donors, self.pipeline_id = (alpha, math.inf, set(), None)`
- `self.training = set()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Dose alpha must be between zero and one')
```


#### Collaborators and side effects

`ValueError`, `set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `load`

```python
def load(cls, path, pipeline_id, alpha=0.1)
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `data = json.loads(Path(path).read_text(encoding='utf-8'))`
- Conditional branch: `data.get('schema_version') != 'dose-calibration/v1' or data.get('pipeline_id') != pipeline_id`.
- `obj, scores = (cls(alpha), [])`
- `records = data.get('records')`
- Conditional branch: `not isinstance(records, list) or not records`.
- `training = set(data.get('training_donor_ids', []))`
- Iteration: `row` over `records`.
- `obj.q, obj.pipeline_id = (conformal_quantile(np.array(scores), alpha), pipeline_id)`
- `obj.training = training`
- `return obj`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
obj
```


Explicitly raised exceptions:

```python
raise ValueError('Dose calibration belongs to a different pipeline')
raise ValueError('Independent dose calibration records are required')
raise ValueError('Dose calibration donors must be unique and disjoint from training')
raise ValueError('Independent reviewed reference dose is required')
```


#### Collaborators and side effects

`Path`, `Path(path).read_text`, `ValueError`, `cls`, `conformal_quantile`, `data.get`, `isinstance`, `json.loads`, `np.array`, `obj.donors.add`, `paired_error`, `row.get`, `row['review_id'].strip`, `scores.append`, `set`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `interval`

```python
def interval(self, grid, donor_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `values = grid_array(grid)`
- Conditional branch: `donor_id in self.donors or donor_id in self.training`.
- `finite = math.isfinite(self.q)`
- `return {'method': 'patient_max_absolute_voxel_error_split_conformal', 'status': 'reference_calibrated' if finite else 'insufficient_calibration', 'alpha': self.alpha, 'target_simultaneous_coverage': 1 - self.alpha, 'n_calibration_patients': len(self.donors), 'radius_gy': self.q if finite else None, 'geometry': {k: deepcopy(v) for k, v in grid.items() if k != 'values'}, 'lower_gy': np.maximum(0, values - self.q).tolist() if finite else None, 'upper_gy': (values + self.q).tolist() if finite else None, 'physical_correctness_established': False, 'optimality_established': False, 'assumptions': ['Independent reference accuracy and patient-level exchangeability.', 'Frozen segmentation, optimizer, dose model, QA protocol and voxel selection.', 'Simultaneous reference-grid coverage is marginal over new patients, not a patient-specific certainty.']}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'method': 'patient_max_absolute_voxel_error_split_conformal', 'status': 'reference_calibrated' if finite else 'insufficient_calibration', 'alpha': self.alpha, 'target_simultaneous_coverage': 1 - self.alpha, 'n_calibration_patients': len(self.donors), 'radius_gy': self.q if finite else None, 'geometry': {k: deepcopy(v) for k, v in grid.items() if k != 'values'}, 'lower_gy': np.maximum(0, values - self.q).tolist() if finite else None, 'upper_gy': (values + self.q).tolist() if finite else None, 'physical_correctness_established': False, 'optimality_established': False, 'assumptions': ['Independent reference accuracy and patient-level exchangeability.', 'Frozen segmentation, optimizer, dose model, QA protocol and voxel selection.', 'Simultaneous reference-grid coverage is marginal over new patients, not a patient-specific certainty.']}
```


Explicitly raised exceptions:

```python
raise ValueError('Inference donor overlaps training or dose calibration')
```


#### Collaborators and side effects

`(values + self.q).tolist`, `ValueError`, `deepcopy`, `grid.items`, `grid_array`, `len`, `math.isfinite`, `np.maximum`, `np.maximum(0, values - self.q).tolist`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["DoseConformal"]
  C --> M0["__init__"]
  C --> M1["load"]
  C --> M2["interval"]
```
