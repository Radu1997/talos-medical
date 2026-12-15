# onkorag\encoders\huggingface.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\encoders\huggingface.py](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/huggingface.py)
Source SHA-256: `16d9c7a741398e310e1445ab12552f8d1e03e90a8185747d8821638d6b6926ed`

## Module documentation

Clinical-text foundation-model features. Never substitutes for image/protein encoders.

## HuggingFaceTextEncoder

Defined at [onkorag\encoders\huggingface.py:10](C:/Users/radur/Desktop/onkorag/src/onkorag/encoders/huggingface.py:10).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `ModalityEncoder`.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'hf_clinical_text'
```


Instance attributes assigned directly in this class: `self._cache`, `self.url`.

### Method `__init__`

```python
def __init__(self, cfg: HuggingFaceCfg, egress)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not cfg.token()`.
- Conditional branch: `cfg.dimensions < 1`.
- `self.cfg, self.dim, self.egress = (cfg, cfg.dimensions, egress)`
- `self.url = cfg.endpoint or f'https://router.huggingface.co/hf-inference/models/{cfg.model}/pipeline/feature-extraction'`
- `egress.check(self.url)`
- `self._cache = {}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Set [huggingface].api_token or HF_TOKEN')
raise ValueError('Embedding dimensions must be positive')
```


#### Collaborators and side effects

`ValueError`, `cfg.token`, `egress.check`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `available`

```python
def available(self, case)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return case.icd10 is not None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
case.icd10 is not None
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

- `vectors = np.stack([self.encode_text(text) for text in patient_embedding_chunks(case)])`
- `vector = vectors.mean(axis=0)`
- `norm = np.linalg.norm(vector)`
- `return vector / norm if norm else vector`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
vector / norm if norm else vector
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.linalg.norm`, `np.stack`, `patient_embedding_chunks`, `self.encode_text`, `vectors.mean`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `encode_text`

```python
def encode_text(self, text)
```

Decorators: none.

Embed a corpus/query string with the exact configured clinical text model.

#### Implementation behavior

- Conditional branch: `not isinstance(text, str) or not text.strip()`.
- Conditional branch: `text not in self._cache`.
- `return self._cache[text].copy()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._cache[text].copy()
```


Explicitly raised exceptions:

```python
raise ValueError('Embedding text must be nonempty')
raise ValueError()
raise ProviderError(f'Expected one finite pooled embedding of dimension {self.dim}') from None
```


#### Collaborators and side effects

`ProviderError`, `ValueError`, `isinstance`, `np.asarray`, `np.isfinite`, `np.isfinite(vector).all`, `post_json`, `self._cache[text].copy`, `self.cfg.token`, `text.strip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["HuggingFaceTextEncoder"]
  C --> M0["__init__"]
  C --> M1["available"]
  C --> M2["_encode"]
  M2 --> M3
  C --> M3["encode_text"]
```
