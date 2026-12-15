# onkorag\rag\retriever.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\rag\retriever.py](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/retriever.py)
Source SHA-256: `81421db73a602bd54ea0c183f40c2f502eea684118f5617d3157338910b1ae4d`

## Module documentation

BM25 with metadata pre-filtering (entity, therapy code). Dense / hybrid retrieval can be
plugged in behind the same interface (e.g. a locally hosted multilingual embedding model).

## BM25Retriever

Defined at [onkorag\rag\retriever.py:20](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/retriever.py:20).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.avgdl`, `self.docs`, `self.idf`, `self.tf`.

### Method `__init__`

```python
def __init__(self, chunks: list[Chunk], k1: float=1.5, b: float=0.75)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.chunks, self.k1, self.b = (chunks, k1, b)`
- `self.docs = [tok(c.text + ' ' + c.source) for c in chunks]`
- `self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)`
- `df = Counter((t for d in self.docs for t in set(d)))`
- `n = len(self.docs)`
- `self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}`
- `self.tf = [Counter(d) for d in self.docs]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Counter`, `df.items`, `len`, `map`, `math.log`, `max`, `set`, `sum`, `tok`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_score`

```python
def _score(self, q: list[str], i: int) -> float
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `dl, tf, s = (len(self.docs[i]), self.tf[i], 0.0)`
- Iteration: `t` over `q`.
- `return s`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
s
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `search`

```python
def search(self, query: str, k: int=5, entity: str | None=None, therapy_code: str | None=None, context: dict | None=None) -> list[tuple[Chunk, float]]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `q = tok(query)`
- `cand = []`
- Iteration: `(i, c)` over `enumerate(self.chunks)`.
- `cand.sort(key=lambda x: -x[1])`
- `return [x for x in cand[:k] if x[1] > 0]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
[x for x in cand[:k] if x[1] > 0]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`HybridRetriever._compatible`, `cand.append`, `cand.sort`, `enumerate`, `self._score`, `tok`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["BM25Retriever"]
  C --> M0["__init__"]
  C --> M1["_score"]
  C --> M2["search"]
  M2 --> M1
```

## HybridRetriever

Defined at [onkorag\rag\retriever.py:54](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/retriever.py:54).

### Class documentation

Metadata-filtered BM25+dense retrieval with an explicit, testable embedder hook.

`embed(texts)` must return one finite vector per text. Dense retrieval is optional;
without it this class retains BM25 behavior. Context filters are conservative:
missing evidence metadata is allowed, but a known conflicting value is excluded.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._index_by_id`, `self._vectors`, `self.chunks`, `self.dense_weight`, `self.embed`, `self.lexical`, `self.lexical_weight`.

### Method `__init__`

```python
def __init__(self, chunks: list[Chunk], embed=None, *, lexical_weight: float=0.5, dense_weight: float=0.5)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `lexical_weight < 0 or dense_weight < 0 or lexical_weight + dense_weight <= 0`.
- `self.chunks = chunks`
- `self.lexical = BM25Retriever(chunks)`
- `self._index_by_id = {c.id: i for i, c in enumerate(chunks)}`
- `self.embed = embed`
- `self.lexical_weight = lexical_weight`
- `self.dense_weight = dense_weight if embed is not None else 0.0`
- `self._vectors = None`
- Conditional branch: `embed is not None`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Hybrid retrieval weights must be nonnegative and nonzero')
```


#### Collaborators and side effects

`BM25Retriever`, `ValueError`, `embed`, `enumerate`, `len`, `self._normalize`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_normalize`

```python
def _normalize(value, count)
```

Decorators: `staticmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `matrix = np.asarray(value, dtype=float)`
- Conditional branch: `matrix.ndim != 2 or matrix.shape[0] != count or (not np.isfinite(matrix).all())`.
- `norms = np.linalg.norm(matrix, axis=1, keepdims=True)`
- `return matrix / np.maximum(norms, 1e-12)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
matrix / np.maximum(norms, 1e-12)
```


Explicitly raised exceptions:

```python
raise ValueError('Embedder must return a finite 2D vector per text')
```


#### Collaborators and side effects

`ValueError`, `np.asarray`, `np.isfinite`, `np.isfinite(matrix).all`, `np.linalg.norm`, `np.maximum`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_compatible`

```python
def _compatible(chunk, context)
```

Decorators: `staticmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not context`.
- Conditional branch: `context.get('entity') and chunk.entity not in ('*', context['entity'])`.
- `checks = (('histology', chunk.histology), ('stage', chunk.stages), ('biomarker', chunk.biomarkers))`
- Iteration: `(key, known)` over `checks`.
- `allowed_types = context.get('source_types')`
- Conditional branch: `allowed_types and chunk.source_type not in allowed_types`.
- `not_after = context.get('not_after')`
- Conditional branch: `not_after and chunk.publication_date and (chunk.publication_date > not_after)`.
- `return True`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
True
False
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`any`, `context.get`, `isinstance`, `requested.split`, `str`, `str(x).casefold`, `str(y).casefold`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `search`

```python
def search(self, query: str, k: int=5, *, context: dict | None=None, entity: str | None=None, therapy_code: str | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `context = dict(context or {})`
- Conditional branch: `entity`.
- `eligible = [i for i, c in enumerate(self.chunks) if self._compatible(c, context) and (not therapy_code or not c.therapy_codes or therapy_code in c.therapy_codes)]`
- Conditional branch: `not eligible or k < 1`.
- `lexical = dict(((self._index_by_id[c.id], score) for c, score in self.lexical.search(query, k=len(self.chunks), entity=entity, therapy_code=therapy_code)))`
- `peak = max(lexical.values(), default=0.0)`
- `lex = np.asarray([lexical.get(i, 0.0) / max(peak, 1e-12) for i in eligible])`
- `dense = np.zeros(len(eligible), dtype=float)`
- Conditional branch: `self.embed is not None`.
- `denom = self.lexical_weight + self.dense_weight`
- `scores = (self.lexical_weight * lex + self.dense_weight * dense) / denom`
- `order = np.argsort(scores)[::-1][:k]`
- `return [(self.chunks[eligible[i]], float(scores[i])) for i in order if scores[i] > 0]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
[]
[(self.chunks[eligible[i]], float(scores[i])) for i in order if scores[i] > 0]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`context.setdefault`, `dict`, `enumerate`, `float`, `len`, `lexical.get`, `lexical.values`, `max`, `np.argsort`, `np.asarray`, `np.clip`, `np.zeros`, `self._compatible`, `self._normalize`, `self.embed`, `self.lexical.search`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["HybridRetriever"]
  C --> M0["__init__"]
  M0 --> M1
  C --> M1["_normalize"]
  C --> M2["_compatible"]
  C --> M3["search"]
  M3 --> M2
  M3 --> M1
```
