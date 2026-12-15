# onkorag\research\patient_drug_lookup.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\patient_drug_lookup.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/patient_drug_lookup.py)
Source SHA-256: `3c33bcdff279f2989617fabc70c4fec9335eecb408baa3cf3fd8858a19a9d3e2`

## Module documentation

Patient-specific public API retrieval. Retrieval relevance is not eligibility.

## PublicDrugLookup

Defined at [onkorag\research\patient_drug_lookup.py:132](C:/Users/radur/Desktop/onkorag/src/onkorag/research/patient_drug_lookup.py:132).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.audit`, `self.cache`, `self.last_request`, `self.limit`, `self.pages`, `self.session`.

### Method `__init__`

```python
def __init__(self, cache, *, session=None, pages=2, limit=25)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cache = Path(cache)`
- `self.cache.mkdir(parents=True, exist_ok=True)`
- `self.session = session or requests.Session()`
- `self.pages = pages`
- `self.limit = limit`
- `self.audit = []`
- `self.last_request = 0.0`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `requests.Session`, `self.cache.mkdir`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `get`

```python
def get(self, url, params)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `key = hashlib.sha256(json.dumps([VERSION, url, params], sort_keys=True).encode()).hexdigest()`
- `path = self.cache / (key + '.json')`
- Conditional branch: `path.exists()`.
- Iteration: `attempt` over `range(3)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
cached['data']
data
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`hashlib.sha256`, `hashlib.sha256(json.dumps([VERSION, url, params], sort_keys=True).encode()).hexdigest`, `json.dumps`, `json.dumps([VERSION, url, params], sort_keys=True).encode`, `json.loads`, `max`, `os.environ.get`, `path.exists`, `path.read_text`, `range`, `response.json`, `response.raise_for_status`, `self.audit.append`, `self.session.get`, `time.monotonic`, `time.sleep`, `time.time`, `wait_turn`, `write_json`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `lookup`

```python
def lookup(self, profile)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.audit = []`
- `labels = {}`
- `literature = {}`
- `trials = {}`
- `errors = []`
- `disease = profile['disease']`
- `specs = query_specs(profile)`
- Iteration: `spec` over `specs`.
- `unique = {}`
- Iteration: `label` over `labels.values()`.
- `return {'version': VERSION, 'profile': profile, 'queries': specs, 'candidates': list(unique.values()), 'literature': list(literature.values()), 'trials': list(trials.values()), 'audit': self.audit, 'errors': errors, 'coverage': 'Bounded public APIs; not exhaustive. Search matches do not establish eligibility.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'version': VERSION, 'profile': profile, 'queries': specs, 'candidates': list(unique.values()), 'literature': list(literature.values()), 'trials': list(trials.values()), 'audit': self.audit, 'errors': errors, 'coverage': 'Bounded public APIs; not exhaustive. Search matches do not establish eligibility.'}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`' '.join`, `' '.join(r.get('purpose', [])).lower`, `' / '.join`, `data.get`, `data.get('meta', {}).get`, `data.get('meta', {}).get('results', {}).get`, `data.get('resultList', {}).get`, `datetime.now`, `datetime.now(timezone.utc).isoformat`, `disease.replace`, `errors.append`, `filter`, `json.dumps`, `json.dumps(r.get('openfda', {})).lower`, `label['drug'].casefold`, `labels.values`, `len`, `list`, `literature.values`, `p.get`, `p.get('identificationModule', {}).get`, `query_specs`, `r.get`, `r.get('openfda', {}).get`, `range`, `safe_term`, `self.audit.append`, `self.get`, `str`, `trials.values`, `type`, `unique.values`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PublicDrugLookup"]
  C --> M0["__init__"]
  C --> M1["get"]
  C --> M2["lookup"]
  M2 --> M1
```
