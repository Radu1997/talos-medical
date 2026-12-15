# onkorag\conformal\adaptive_domains.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\conformal\adaptive_domains.py](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/adaptive_domains.py)
Source SHA-256: `8e10b342b2787178a69682a49a7db70fefbc5ef189c15cf4f02d3061514393a0`

## Module documentation

Separate adaptive conformal policies for externally reviewed study and structure errors.

Scores must be defined against independent ground truth before calibration. Never
update from model confidence, synthetic labels, or unreviewed model outputs.

## AdaptiveCoverage

Defined at [onkorag\conformal\adaptive_domains.py:12](C:/Users/radur/Desktop/onkorag/src/onkorag/conformal/adaptive_domains.py:12).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
domain: str
alpha: float = 0.1
gamma: float = 0.01
minimum_calibration: int = 30
scores: list[float] = field(default_factory=list)
effective_alpha: float = None
reviewed_ids: set[str] = field(default_factory=set)
```


Instance attributes assigned directly in this class: `self.effective_alpha`.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.domain not in ('study', 'structure') or not 0 < self.alpha < 1 or (not 0 < self.gamma < 1) or (self.minimum_calibration < 1)`.
- Conditional branch: `self.effective_alpha is None`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid coverage policy configuration')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `threshold`

```python
def threshold(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `len(self.scores) < self.minimum_calibration`.
- `rank = math.ceil((len(self.scores) + 1) * (1 - self.effective_alpha))`
- Conditional branch: `rank > len(self.scores)`.
- `return sorted(self.scores)[max(0, rank - 1)]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
math.inf
sorted(self.scores)[max(0, rank - 1)]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`, `math.ceil`, `max`, `sorted`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `observe_review`

```python
def observe_review(self, item_id, score, *, independent_review, label_source)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not independent_review or label_source != 'independent_ground_truth'`.
- Conditional branch: `not item_id or item_id in self.reviewed_ids`.
- Conditional branch: `isinstance(score, bool) or not isinstance(score, (int, float)) or (not math.isfinite(score)) or (score < 0)`.
- `threshold = self.threshold()`
- `covered = None if threshold is None else score <= threshold`
- Conditional branch: `covered is not None`.
- `self.reviewed_ids.add(item_id)`
- `self.scores.append(float(score))`
- `return {'covered': covered, 'calibration_count': len(self.scores), 'effective_alpha': self.effective_alpha}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'covered': covered, 'calibration_count': len(self.scores), 'effective_alpha': self.effective_alpha}
```


Explicitly raised exceptions:

```python
raise ValueError('An independent ground-truth review is required')
raise ValueError('Review identity is missing or already used')
raise ValueError('Score must be finite and nonnegative')
```


#### Collaborators and side effects

`ValueError`, `float`, `int`, `isinstance`, `len`, `math.isfinite`, `max`, `min`, `self.reviewed_ids.add`, `self.scores.append`, `self.threshold`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `report`

```python
def report(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `threshold = self.threshold()`
- `return {'domain': self.domain, 'status': 'uncalibrated' if threshold is None else 'calibrated_research', 'calibration_count': len(self.scores), 'target_coverage': 1 - self.alpha, 'effective_alpha': self.effective_alpha, 'threshold': threshold if threshold is not None and math.isfinite(threshold) else None, 'threshold_unbounded': threshold is not None and math.isinf(threshold), 'interpretation': 'Coverage requires a defined outcome, representative independent labels and evaluation; it does not establish clinical correctness.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'domain': self.domain, 'status': 'uncalibrated' if threshold is None else 'calibrated_research', 'calibration_count': len(self.scores), 'target_coverage': 1 - self.alpha, 'effective_alpha': self.effective_alpha, 'threshold': threshold if threshold is not None and math.isfinite(threshold) else None, 'threshold_unbounded': threshold is not None and math.isinf(threshold), 'interpretation': 'Coverage requires a defined outcome, representative independent labels and evaluation; it does not establish clinical correctness.'}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`, `math.isfinite`, `math.isinf`, `self.threshold`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["AdaptiveCoverage"]
  C --> M0["__post_init__"]
  C --> M1["threshold"]
  C --> M2["observe_review"]
  M2 --> M1
  C --> M3["report"]
  M3 --> M1
```
