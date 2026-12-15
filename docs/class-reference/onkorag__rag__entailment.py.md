# onkorag\rag\entailment.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\rag\entailment.py](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/entailment.py)
Source SHA-256: `09f5488dab3427699f857fea3786b6fac2f262ca6f082a97f3a73a5246ed71e8`

## Module documentation

Local, pinned NLI scoring. Evidence is the premise; the claim is the hypothesis.

## NLIScorer

Defined at [onkorag\rag\entailment.py:10](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/entailment.py:10).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.backend`, `self.cfg`, `self.identity`, `self.mapping`, `self.model`, `self.tokenizer`.

### Method `__init__`

```python
def __init__(self, cfg=None, *, backend=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cfg = cfg or ClaimScorerCfg()`
- `self.identity = {'backend': 'local_nli', **asdict(self.cfg), 'aggregation': 'min_citation_entailment_times_one_minus_contradiction/v1'}`
- `self.backend = backend`
- `self.model = self.tokenizer = None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`ClaimScorerCfg`, `asdict`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_infer`

```python
def _infer(self, premise, hypothesis)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Protected execution with handlers for ImportError.
- Conditional branch: `self.model is None`.
- `encoded = self.tokenizer(premise, hypothesis, truncation=False, return_tensors='pt', verbose=False)`
- `limit = min(self.cfg.max_tokens, self.tokenizer.model_max_length, getattr(self.model.config, 'max_position_embeddings', self.cfg.max_tokens))`
- Conditional branch: `encoded['input_ids'].shape[1] > limit`.
- Context-managed execution: `torch.inference_mode()`.
- `return {label: probabilities[index] for label, index in self.mapping.items()}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
{label: probabilities[index] for label, index in self.mapping.items()}
```


Explicitly raised exceptions:

```python
raise RuntimeError('Install NLI dependencies: python -m pip install -e ".[nli]"') from None
raise ValueError('NLI model must explicitly map entailment, neutral and contradiction labels')
```


#### Collaborators and side effects

`AutoModelForSequenceClassification.from_pretrained`, `AutoModelForSequenceClassification.from_pretrained(self.cfg.model, **kw).to`, `AutoModelForSequenceClassification.from_pretrained(self.cfg.model, **kw).to(os.getenv('ONKORAG_SCORER_DEVICE', 'cpu')).eval`, `AutoTokenizer.from_pretrained`, `Path`, `Path(__file__).resolve`, `RuntimeError`, `ValueError`, `dict`, `encoded.items`, `getattr`, `int`, `min`, `os.getenv`, `self.mapping.items`, `self.model`, `self.model(**{k: v.to(self.model.device) for k, v in encoded.items()}).logits.softmax`, `self.model(**{k: v.to(self.model.device) for k, v in encoded.items()}).logits.softmax(dim=-1)[0].cpu`, `self.model(**{k: v.to(self.model.device) for k, v in encoded.items()}).logits.softmax(dim=-1)[0].cpu().tolist`, `self.model.config.id2label.items`, `self.tokenizer`, `set`, `str`, `str(v).lower`, `torch.inference_mode`, `v.to`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `assess`

```python
def assess(self, claim, cited)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `result = {'score': 0.0, 'status': 'no_evidence', 'scorer': self.identity, 'citations': []}`
- Conditional branch: `not isinstance(claim, str) or not claim.strip() or (not cited)`.
- `scores = []`
- Iteration: `item` over `cited`.
- `result.update(score=min(scores), status='scored')`
- `return result`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid NLI probability distribution')
```


#### Collaborators and side effects

`ValueError`, `any`, `claim.strip`, `isinstance`, `item.text.strip`, `math.isclose`, `math.isfinite`, `min`, `probabilities.values`, `result.update`, `result['citations'].append`, `scores.append`, `self.backend or self._infer`, `set`, `sum`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `__call__`

```python
def __call__(self, claim, cited)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.assess(claim, cited)['score']`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.assess(claim, cited)['score']
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.assess`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["NLIScorer"]
  C --> M0["__init__"]
  C --> M1["_infer"]
  C --> M2["assess"]
  C --> M3["__call__"]
  M3 --> M2
```

## MockSupportScorer

Defined at [onkorag\rag\entailment.py:70](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/entailment.py:70).

### Class documentation

Exact-substring fixture scorer; never selected for live inference.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
identity = {'backend': 'mock_exact_extract', 'version': 1}
```


Instance attributes assigned directly in this class: none detected.

### Method `assess`

```python
def assess(self, claim, cited)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `score = float(bool(claim.strip()) and bool(cited) and all((claim.strip() in c.text for c in cited)))`
- `return {'score': score, 'status': 'scored' if claim.strip() and cited else 'no_evidence', 'scorer': self.identity, 'citations': []}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'score': score, 'status': 'scored' if claim.strip() and cited else 'no_evidence', 'scorer': self.identity, 'citations': []}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`all`, `bool`, `claim.strip`, `float`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `__call__`

```python
def __call__(self, claim, cited)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.assess(claim, cited)['score']`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.assess(claim, cited)['score']
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.assess`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["MockSupportScorer"]
  C --> M0["assess"]
  C --> M1["__call__"]
  M1 --> M0
```
