# onkorag\rag\pubmed.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\rag\pubmed.py](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/pubmed.py)
Source SHA-256: `349f31c3f0f9f708352e2792734c157bb50f8482b6163df39a6687f77fc33a66`

## Module documentation

Frozen PubMed XML snapshots: reproducible disease/variant retrieval without live crawling.

## PubMedPrefetch

Defined at [onkorag\rag\pubmed.py:61](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/pubmed.py:61).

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
def __init__(self, chunks, overrides=None, k=3)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.retriever, self.overrides, self.k = (BM25Retriever(chunks), overrides or {}, k)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`BM25Retriever`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `__call__`

```python
def __call__(self, case)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `queries = [self.overrides[case.pseudonym]] if case.pseudonym in self.overrides else automatic_queries(case)`
- `evidence = {}`
- Iteration: `query` over `queries`.
- `return (queries, list(evidence.values()))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(queries, list(evidence.values()))
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Evidence`, `automatic_queries`, `evidence.values`, `list`, `self.retriever.search`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PubMedPrefetch"]
  C --> M0["__init__"]
  C --> M1["__call__"]
```
