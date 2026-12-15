# onkorag\model\viability.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\model\viability.py](C:/Users/radur/Desktop/onkorag/src/onkorag/model/viability.py)
Source SHA-256: `8569c7a82c0a966cf049a51e0761e04015674ffefffe7de01794b29f63730e85`

## Module documentation

Assay-trained bounded regression. Boltz affinity is a feature, never a viability label.

## ViabilityModel

Defined at [onkorag\model\viability.py:72](C:/Users/radur/Desktop/onkorag/src/onkorag/model/viability.py:72).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.data`, `self.donors`.

### Method `__init__`

```python
def __init__(self, path, feature_spec)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.data = json.loads(Path(path).read_text(encoding='utf-8'))`
- `d = self.data`
- Conditional branch: `d['schema_version'] != 'viability-model/v1' or d['feature_spec'] != feature_spec`.
- `n = feature_spec['embedding_dimensions'] + 10`
- Iteration: `k` over `('mean', 'scale', 'coef', 'lower', 'upper')`.
- Conditional branch: `np.any(np.array(d['scale']) <= 0) or not np.isfinite(d['intercept']) or np.any(np.array(d['lower']) > d['upper'])`.
- `self.donors = set(d['training_donor_ids']) | set(d['validation_donor_ids'])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Viability model feature/protocol mismatch')
raise ValueError('Invalid viability model dimensions')
raise ValueError('Invalid viability model parameters')
```


#### Collaborators and side effects

`Path`, `Path(path).read_text`, `ValueError`, `json.loads`, `len`, `np.any`, `np.array`, `np.isfinite`, `set`, `vector`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `predict`

```python
def predict(self, features, donor)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `donor in self.donors`.
- `x, d = (vector(features), self.data)`
- Conditional branch: `len(x) != len(d['coef'])`.
- Conditional branch: `np.any(x < np.array(d['lower']) - 1e-08) or np.any(x > np.array(d['upper']) + 1e-08)`.
- `return float(sigmoid((x - d['mean']) / d['scale'] @ d['coef'] + d['intercept']))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
float(sigmoid((x - d['mean']) / d['scale'] @ d['coef'] + d['intercept']))
```


Explicitly raised exceptions:

```python
raise ValueError('Inference donor overlaps viability fitting/validation')
raise ValueError('Invalid inference dimensions')
```


#### Collaborators and side effects

`ValueError`, `float`, `len`, `np.any`, `np.array`, `sigmoid`, `vector`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ViabilityModel"]
  C --> M0["__init__"]
  C --> M1["predict"]
```
