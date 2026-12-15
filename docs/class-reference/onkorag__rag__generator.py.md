# onkorag\rag\generator.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\rag\generator.py](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/generator.py)
Source SHA-256: `414475e29c1948f7130cf347a2706d5547c595617c4dcc9745d456a39a11fc77`

## Module documentation

Builds the prompt from the MINIMISED case + conformal candidate set + retrieved evidence,
parses structured output, and scores each claim's support by its cited chunk.

## Claim

Defined at [onkorag\rag\generator.py:56](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/generator.py:56).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
therapy: str
text: str
citations: list[str]
score: float
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Claim"]
```

## RationaleGenerator

Defined at [onkorag\rag\generator.py:63](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/generator.py:63).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.by_id`, `self.scorer`.

### Method `__init__`

```python
def __init__(self, retriever: BM25Retriever, llm: LLM, k: int=3, *, scorer=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.ret, self.llm, self.k = (retriever, llm, k)`
- `self.scorer = scorer or NLIScorer()`
- `self.by_id = {c.id: c for c in retriever.chunks}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`NLIScorer`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, case: PatientCase, labels: list[str]) -> list[Claim]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `context = {'entity': case.entity, 'histology': case.icdo3_morphology, 'stage': case.uicc_stage, 'biomarker': list(case.biomarkers.values()), 'not_after': date.today().isoformat()}`
- `candidates = []`
- Iteration: `lab` over `labels`.
- `user = '### DATA\n' + json.dumps({'case': case_summary(case), 'candidates': candidates}, ensure_ascii=False)`
- `out = self.llm.complete_json(SYSTEM, user)`
- `claims = []`
- `allowed = {lab: {e['id'] for e in cand['evidence']} for lab, cand in zip(labels, candidates)}`
- Iteration: `opt` over `out.get('options', [])`.
- `return claims`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
claims
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Claim`, `candidates.append`, `case.biomarkers.values`, `case_summary`, `cl.get`, `claims.append`, `date.today`, `date.today().isoformat`, `ev.values`, `json.dumps`, `lab.split`, `list`, `opt.get`, `out.get`, `query_for`, `self.llm.complete_json`, `self.ret.search`, `self.scorer.assess`, `zip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `scores`

```python
def scores(claims: list[Claim]) -> np.ndarray
```

Decorators: `staticmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return np.array([c.score for c in claims])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
np.array([c.score for c in claims])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.array`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RationaleGenerator"]
  C --> M0["__init__"]
  C --> M1["run"]
  C --> M2["scores"]
```
