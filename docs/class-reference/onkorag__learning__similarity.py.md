# onkorag\learning\similarity.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\learning\similarity.py](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/similarity.py)
Source SHA-256: `1f7669851b1dd253f5f7bf2720a3d0405bb497f533f28cbeba8c29a79e0ed3b1`

## Module documentation

Care-plan content similarity: structured actions + ROUGE-L + real BERTScore.

## BertSimilarity

Defined at [onkorag\learning\similarity.py:35](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/similarity.py:35).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.identity`, `self.scorer`.

### Method `__init__`

```python
def __init__(self, model='distilbert-base-uncased')
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Protected execution with handlers for ImportError.
- `self.scorer = BERTScorer(model_type=model, lang='en', rescale_with_baseline=False, device=os.getenv('ONKORAG_SCORER_DEVICE', 'cpu'))`
- `self.identity = {'backend': 'bert-score', 'model': model, 'hash': self.scorer.hash}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise RuntimeError('Install the training extra: pip install -e ".[training]". BERTScore is not replaced by a lexical proxy.') from None
```


#### Collaborators and side effects

`BERTScorer`, `RuntimeError`, `os.getenv`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `__call__`

```python
def __call__(self, a, b)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `tokenizer = self.scorer._tokenizer`
- `limit = getattr(self.scorer._model.config, 'max_position_embeddings', 512)`
- `lengths = [len(tokenizer.encode(x, truncation=False)) for x in (a, b)]`
- `_, _, f = self.scorer.score([a], [b])`
- `return (float(f[0]), max(lengths) > limit)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(float(f[0]), max(lengths) > limit)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`float`, `getattr`, `len`, `max`, `self.scorer.score`, `tokenizer.encode`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["BertSimilarity"]
  C --> M0["__init__"]
  C --> M1["__call__"]
```

## PlanSimilarity

Defined at [onkorag\learning\similarity.py:52](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/similarity.py:52).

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
def __init__(self, semantic, threshold=0.85, structural_floor=0.9)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not 0 <= threshold <= 1 or not 0 <= structural_floor <= 1`.
- `self.semantic, self.threshold, self.floor = (semantic, threshold, structural_floor)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Similarity thresholds must lie in [0,1]')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `compare`

```python
def compare(self, generated, reference)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `a, ac = content(generated)`
- `b, bc = content(reference)`
- `rouge = rouge_l(a, b)`
- `bert, truncated = self.semantic(a, b) if a and b else (0.0, False)`
- Conditional branch: `not math.isfinite(bert)`.
- `structured = 2 * len(ac & bc) / (len(ac) + len(bc)) if ac and bc else 0.0`
- `reward = 0.2 * rouge + 0.4 * max(0.0, min(1.0, bert)) + 0.4 * structured`
- `return {'rouge_l_f1': rouge, 'bertscore_f1': bert, 'structured_action_f1': structured, 'composite': reward, 'weights': {'rouge_l': 0.2, 'bertscore': 0.4, 'structured': 0.4}, 'close_enough': bool(a and b and (reward >= self.threshold) and (structured >= self.floor) and (not truncated)), 'semantic_truncated': truncated, 'semantic_backend': self.semantic.identity, 'note': 'Text/action similarity is not clinical correctness, entailment or safety validation.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'rouge_l_f1': rouge, 'bertscore_f1': bert, 'structured_action_f1': structured, 'composite': reward, 'weights': {'rouge_l': 0.2, 'bertscore': 0.4, 'structured': 0.4}, 'close_enough': bool(a and b and (reward >= self.threshold) and (structured >= self.floor) and (not truncated)), 'semantic_truncated': truncated, 'semantic_backend': self.semantic.identity, 'note': 'Text/action similarity is not clinical correctness, entailment or safety validation.'}
```


Explicitly raised exceptions:

```python
raise ValueError('Non-finite BERTScore')
```


#### Collaborators and side effects

`ValueError`, `bool`, `content`, `len`, `math.isfinite`, `max`, `min`, `rouge_l`, `self.semantic`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PlanSimilarity"]
  C --> M0["__init__"]
  C --> M1["compare"]
```
