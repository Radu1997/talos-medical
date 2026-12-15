# onkorag\public\gdc.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\public\gdc.py](C:/Users/radur/Desktop/onkorag/src/onkorag/public/gdc.py)
Source SHA-256: `0864ee290e253b1077d75a0e59ce125955eb9b411f7a2be1e3266024268d18a0`

## Module documentation

Genomic Data Commons (https://api.gdc.cancer.gov) crawler with an on-disk JSONL cache.

Endpoints used: /cases (clinical), /ssm_occurrences (somatic mutations, gene panel only),
/files (diagnostic slide pointers). Open-access data only; no token needed.

## GDCClient

Defined at [onkorag\public\gdc.py:76](C:/Users/radur/Desktop/onkorag/src/onkorag/public/gdc.py:76).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 7. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, session: requests.Session | None=None, page_size: int=500, pause: float=0.2, retries: int=4, timeout: float=120.0, api: str=API)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.s, self.size, self.pause = (session or requests.Session(), page_size, pause)`
- `self.retries, self.timeout, self.api = (retries, timeout, api.rstrip('/'))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`api.rstrip`, `requests.Session`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_post`

```python
def _post(self, endpoint: str, body: dict) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Iteration: `attempt` over `range(self.retries)`.
- `raise RuntimeError('unreachable')`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
r.json()
```


Explicitly raised exceptions:

```python
raise requests.HTTPError(f'{r.status_code}')
raise
raise RuntimeError('unreachable')
```


#### Collaborators and side effects

`RuntimeError`, `r.json`, `r.raise_for_status`, `range`, `requests.HTTPError`, `self.s.post`, `time.sleep`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `paginate`

```python
def paginate(self, endpoint: str, filters: dict, fields: list[str]) -> Iterator[dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `start = 0`
- Repeated execution while `True`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`','.join`, `data.get`, `data.get('pagination', {}).get`, `len`, `self._post`, `time.sleep`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `cases`

```python
def cases(self, projects: list[str]) -> Iterator[dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.paginate('cases', _in('project.project_id', projects), CASE_FIELDS)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.paginate('cases', _in('project.project_id', projects), CASE_FIELDS)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_in`, `self.paginate`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `cases_by_submitter_ids`

```python
def cases_by_submitter_ids(self, project: str, submitter_ids: list[str]) -> Iterator[dict]
```

Decorators: none.

Fetch only the requested public TCGA cases and treatment/staging fields.

#### Implementation behavior

- Conditional branch: `not submitter_ids`.
- `filters = _and(_in('project.project_id', [project]), _in('submitter_id', sorted(set(submitter_ids))))`
- `return self.paginate('cases', filters, CLINICAL_CONTEXT_FIELDS)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
iter(())
self.paginate('cases', filters, CLINICAL_CONTEXT_FIELDS)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_and`, `_in`, `iter`, `self.paginate`, `set`, `sorted`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `mutations`

```python
def mutations(self, projects: list[str], genes: list[str]=GENE_PANEL) -> Iterator[dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `f = _and(_in('case.project.project_id', projects), _in('ssm.consequence.transcript.gene.symbol', genes))`
- `return self.paginate('ssm_occurrences', f, SSM_FIELDS)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.paginate('ssm_occurrences', f, SSM_FIELDS)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_and`, `_in`, `self.paginate`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `diagnostic_slides`

```python
def diagnostic_slides(self, projects: list[str]) -> Iterator[dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `f = _and(_in('cases.project.project_id', projects), _in('data_type', ['Slide Image']), _in('experimental_strategy', ['Diagnostic Slide']), _in('access', ['open']))`
- `return self.paginate('files', f, FILE_FIELDS)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.paginate('files', f, FILE_FIELDS)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_and`, `_in`, `self.paginate`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["GDCClient"]
  C --> M0["__init__"]
  C --> M1["_post"]
  C --> M2["paginate"]
  M2 --> M1
  C --> M3["cases"]
  M3 --> M2
  C --> M4["cases_by_submitter_ids"]
  M4 --> M2
  C --> M5["mutations"]
  M5 --> M2
  C --> M6["diagnostic_slides"]
  M6 --> M2
```
