# onkorag\integrations\drug_models.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\integrations\drug_models.py](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/drug_models.py)
Source SHA-256: `f2ca5b1896db713ae65c65c9321542b31836ea15b840d9100875422de554365e`

## Module documentation

Native molecular NIM clients and local omics/assay workflow orchestration.

## NativeClient

Defined at [onkorag\integrations\drug_models.py:51](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/drug_models.py:51).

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
def __init__(self, cfg, egress)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not cfg.enabled`.
- Iteration: `v` over `(cfg.model, cfg.revision, cfg.endpoint)`.
- `number(cfg.timeout, True)`
- `egress.check(cfg.endpoint)`
- `parsed = urlparse(cfg.endpoint)`
- Conditional branch: `parsed.scheme not in {'https', 'http'} or parsed.username or parsed.password or parsed.query or parsed.fragment or (parsed.scheme != 'https' and parsed.hostname not in {'localhost', '127.0.0.1'})`.
- `self.cfg, self.egress = (cfg, egress)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Enable the selected native model service')
raise ValueError('Native remote endpoints require HTTPS without URL credentials')
```


#### Collaborators and side effects

`ValueError`, `egress.check`, `number`, `text`, `urlparse`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `call`

```python
def call(self, payload)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `data = post_json(self.cfg.endpoint, payload, self.cfg.token(), self.cfg.timeout, self.egress)`
- Conditional branch: `not isinstance(data, dict)`.
- Protected execution with handlers for (ValueError, TypeError).
- `trace = {'model': self.cfg.model, 'configured_revision': self.cfg.revision, 'request_hash': digest(payload), 'response_hash': response_hash, 'revision_attested_by_provider': False}`
- `return (data, trace)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(data, trace)
```


Explicitly raised exceptions:

```python
raise ProviderError('Native inference requires a completed JSON object')
raise ProviderError('Native inference returned nonfinite or invalid JSON values') from None
```


#### Collaborators and side effects

`ProviderError`, `digest`, `isinstance`, `post_json`, `self.cfg.token`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["NativeClient"]
  C --> M0["__init__"]
  C --> M1["call"]
```

## GenMol

Defined at [onkorag\integrations\drug_models.py:89](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/drug_models.py:89).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `NativeClient`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `generate`

```python
def generate(self, seed, count)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `data, trace = self.call({'smiles': seed, 'num_molecules': count, 'unique': True, 'scoring': 'QED'})`
- `molecules = data.get('molecules')`
- Conditional branch: `not isinstance(molecules, list)`.
- `return ([m['smiles'] for m in molecules], trace)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
([m['smiles'] for m in molecules], trace)
```


Explicitly raised exceptions:

```python
raise ProviderError('Invalid GenMol response')
```


#### Collaborators and side effects

`ProviderError`, `data.get`, `isinstance`, `self.call`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["GenMol"]
  C --> M0["generate"]
```

## MolMIM

Defined at [onkorag\integrations\drug_models.py:98](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/drug_models.py:98).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `NativeClient`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `generate`

```python
def generate(self, seed, count)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `data, trace = self.call({'smi': seed, 'num_molecules': count, 'algorithm': 'CMA-ES', 'property_name': 'QED', 'iterations': 10, 'particles': 20})`
- `generated = data.get('generated')`
- Conditional branch: `generated is None and 'molecules' in data`.
- Conditional branch: `not isinstance(generated, list) or any((not isinstance(s, str) for s in generated))`.
- `return (generated, trace)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(generated, trace)
```


Explicitly raised exceptions:

```python
raise ProviderError('Invalid hosted MolMIM molecules')
raise ProviderError('Invalid MolMIM generate response; expected a SMILES list')
```


#### Collaborators and side effects

`ProviderError`, `any`, `data.get`, `isinstance`, `json.loads`, `self.call`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["MolMIM"]
  C --> M0["generate"]
```

## Boltz2

Defined at [onkorag\integrations\drug_models.py:123](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/drug_models.py:123).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `NativeClient`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `bind`

```python
def bind(self, protein, smiles)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not isinstance(protein, str) or not 1 <= len(protein) <= 4096 or (not set(protein) <= set('ACDEFGHIKLMNPQRSTVWYX'))`.
- `data, trace = self.call({'polymers': [{'id': 'A', 'molecule_type': 'protein', 'sequence': protein}], 'ligands': [{'id': 'L1', 'smiles': smiles, 'predict_affinity': True}], 'diffusion_samples': 1})`
- `affinity = data.get('affinities', {}).get('L1', {})`
- `values = {}`
- Iteration: `k` over `('affinity_pred_value', 'affinity_probability_binary')`.
- Conditional branch: `not 0 <= values['affinity_probability_binary'] <= 1`.
- `return ({**values, 'affinity_units': 'log10_IC50_micromolar', 'endpoint': 'binding_not_cell_viability'}, trace)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
({**values, 'affinity_units': 'log10_IC50_micromolar', 'endpoint': 'binding_not_cell_viability'}, trace)
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid target protein sequence')
raise ProviderError('Missing or invalid Boltz-2 affinity result')
raise ProviderError('Invalid Boltz binder probability')
```


#### Collaborators and side effects

`ProviderError`, `ValueError`, `affinity.get`, `data.get`, `data.get('affinities', {}).get`, `float`, `isinstance`, `len`, `math.isfinite`, `self.call`, `set`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Boltz2"]
  C --> M0["bind"]
```
