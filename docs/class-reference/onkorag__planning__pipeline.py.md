# onkorag\planning\pipeline.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\planning\pipeline.py](C:/Users/radur/Desktop/onkorag/src/onkorag/planning/pipeline.py)
Source SHA-256: `bddf0a4c3b85d47090159da658409da759e7a2b115033776058649ef3c10bb8e`

## Module documentation

End-to-end orchestration. See docs/ARCHITECTURE.md for the sequence diagram.

## OncoPipeline

Defined at [onkorag\planning\pipeline.py:33](C:/Users/radur/Desktop/onkorag/src/onkorag/planning/pipeline.py:33).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 7. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.claim_filter`, `self.clf`, `self.cp`.

### Method `__init__`

```python
def __init__(self, cfg: Config, featurizer: Featurizer, generator: RationaleGenerator, rules: list[ActionabilityRule], audit: AuditLog)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cfg, self.feat, self.gen, self.rules, self.audit = (cfg, featurizer, generator, rules, audit)`
- `self.clf = TreatmentClassifier()`
- `c = cfg.conformal`
- `self.cp = SplitConformal(c.alpha_treatment, c.score, c.mondrian_min_n)`
- `self.claim_filter = ConformalClaimFilter(c.alpha_claims)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`ConformalClaimFilter`, `SplitConformal`, `TreatmentClassifier`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fit`

```python
def fit(self, cases: list[PatientCase]) -> 'OncoPipeline'
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cases = [c for c in cases if c.board_label]`
- `self.feat.fit(cases)`
- `self.clf.fit(self.feat.transform(cases), [c.board_label for c in cases])`
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.clf.fit`, `self.feat.fit`, `self.feat.transform`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `calibrate`

```python
def calibrate(self, cases: list[PatientCase]) -> 'OncoPipeline'
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cases = [c for c in cases if c.board_label]`
- `P = self.clf.predict_proba(self.feat.transform(cases))`
- `y = self.clf.index([c.board_label for c in cases])`
- `groups = [c.entity for c in cases] if self.cfg.conformal.mondrian_by_entity else None`
- `self.cp.calibrate(P, y, groups)`
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.clf.index`, `self.clf.predict_proba`, `self.cp.calibrate`, `self.feat.transform`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `calibrate_claims`

```python
def calibrate_claims(self, annotated: list[tuple[np.ndarray, np.ndarray]]) -> 'OncoPipeline'
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.claim_filter.calibrate(annotated)`
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.claim_filter.calibrate`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `predict_set`

```python
def predict_set(self, case: PatientCase) -> tuple[list[str], dict[str, float], bool]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `p = self.clf.predict_proba(self.feat.transform([case]))[0]`
- `group = case.entity if self.cfg.conformal.mondrian_by_entity else None`
- `idx = self.cp.predict_sets(p[None, :], None if group is None else [group])[0]`
- `_, cond = self.cp.threshold(group)`
- `labels = [self.clf.classes_[i] for i in sorted(idx, key=lambda i: -p[i])]`
- `probs = {self.clf.classes_[i]: float(p[i]) for i in np.argsort(-p)}`
- `return (labels, probs, cond)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(labels, probs, cond)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`float`, `np.argsort`, `self.clf.predict_proba`, `self.cp.predict_sets`, `self.cp.threshold`, `self.feat.transform`, `sorted`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `research_hypotheses`

```python
def research_hypotheses(self, case: PatientCase) -> list[str]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `out = []`
- Iteration: `v` over `case.variants`.
- `return out`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
out
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`match`, `out.append`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, case: PatientCase) -> Report
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `c = self.cfg.conformal`
- `labels, probs, cond = self.predict_set(case)`
- `status, reason = ('suggest', None)`
- Conditional branch: `len(labels) == 0`.
- `kept, dropped = ([], 0)`
- Conditional branch: `status == 'suggest'`.
- `report = Report(pseudonym=case.pseudonym, entity=case.entity, status=status, defer_reason=reason, alpha_treatment=c.alpha_treatment, prediction_set=labels, probabilities=probs, group_conditional=cond, alpha_claims=c.alpha_claims, claim_threshold=float(self.claim_filter.tau), claims=kept, claims_dropped=dropped, research_hypotheses=self.research_hypotheses(case))`
- `self.audit.write('recommendation_draft', case.pseudonym, report.to_dict(), model_version=report.model_version, set_size=len(labels), status=status)`
- `return report`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
report
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(~mask).sum`, `KeptClaim`, `Report`, `float`, `int`, `len`, `np.array`, `report.to_dict`, `round`, `self.audit.write`, `self.claim_filter.keep`, `self.gen.run`, `self.gen.scores`, `self.predict_set`, `self.research_hypotheses`, `zip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["OncoPipeline"]
  C --> M0["__init__"]
  C --> M1["fit"]
  C --> M2["calibrate"]
  C --> M3["calibrate_claims"]
  C --> M4["predict_set"]
  C --> M5["research_hypotheses"]
  C --> M6["run"]
  M6 --> M4
  M6 --> M5
```
