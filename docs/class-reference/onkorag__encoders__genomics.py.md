# onkorag\encoders\genomics.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\encoders\genomics.py](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/genomics.py)
Source SHA-256: `c109e176ea887a45e309626b07267faa1316d19ada222cb6e1504a58b3184f10`

## Module documentation

Genomics.

ActionabilityEncoder (implemented): looks up variants in a LOCAL curated actionability table
(e.g. a CIViC export, or OncoKB if your licence allows). This is the signal MTBs actually use.

VariantEffect scorers (hooks): AlphaGenome is an external API -> blocked by EgressPolicy unless
explicitly allow-listed after a DPIA. Evo 2 can run on-prem but needs large GPUs.
Both score *regulatory / pathogenicity* effects, not drug response.

## ActionabilityRule

Defined at [onkorag\encoders\genomics.py:28](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/genomics.py:28).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
gene: str
alteration: str
entity: str
therapy_code: str
drug_class: str
level: str
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ActionabilityRule"]
```

## ActionabilityEncoder

Defined at [onkorag\encoders\genomics.py:52](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/genomics.py:52).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `ModalityEncoder`.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'genomics'
```


Instance attributes assigned directly in this class: `self.dim`.

### Method `__init__`

```python
def __init__(self, rules: list[ActionabilityRule], therapy_codes=('ZS', 'IM', 'HO', 'CH'))
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.rules, self.codes = (rules, list(therapy_codes))`
- `self.dim = len(self.codes) + 2`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`, `list`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `available`

```python
def available(self, case: PatientCase) -> bool
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return bool(case.variants) or bool(case.biomarkers)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
bool(case.variants) or bool(case.biomarkers)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`bool`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_encode`

```python
def _encode(self, case: PatientCase) -> np.ndarray
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `best = dict.fromkeys(self.codes, 0.0)`
- Iteration: `v` over `case.variants`.
- `tmb = _to_float(case.biomarkers.get('TMB'))`
- `msi_h = 1.0 if 'MSI-H' in case.biomarkers.values() else 0.0`
- `return np.array([best[c] for c in self.codes] + [np.log1p(tmb or 0.0), msi_h])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.array([best[c] for c in self.codes] + [np.log1p(tmb or 0.0), msi_h])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`LEVELS.get`, `_to_float`, `case.biomarkers.get`, `case.biomarkers.values`, `dict.fromkeys`, `match`, `max`, `np.array`, `np.log1p`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ActionabilityEncoder"]
  C --> M0["__init__"]
  C --> M1["available"]
  C --> M2["_encode"]
```

## VariantEffectScorer

Defined at [onkorag\encoders\genomics.py:80](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/genomics.py:80).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `Protocol`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `score`

```python
def score(self, v: Variant) -> float | None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `...`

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
  C["VariantEffectScorer"]
  C --> M0["score"]
```

## AlphaGenomeScorer

Defined at [onkorag\encoders\genomics.py:84](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/genomics.py:84).

### Class documentation

Skeleton. Sends variant coordinates to Google's API -> requires DPIA + allow-listing.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, api_url: str, api_key: str, egress: EgressPolicy)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `egress.check(api_url)`
- `self.api_url, self.api_key = (api_url, api_key)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`egress.check`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `score`

```python
def score(self, v: Variant) -> float | None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `raise NotImplementedError('wire up the official alphagenome client here')`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise NotImplementedError('wire up the official alphagenome client here')
```


#### Collaborators and side effects

`NotImplementedError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["AlphaGenomeScorer"]
  C --> M0["__init__"]
  C --> M1["score"]
```
