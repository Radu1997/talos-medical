# onkorag\development\local_cohort_handlers.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\local_cohort_handlers.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/local_cohort_handlers.py)
Source SHA-256: `ab003c8a302b63ba7f0c3236b355508a4c9e0444398055eca774eaf788c43a65`

## Module documentation

Local-only evidence inventory. No network, inference, or synthetic alleles.

## CacheOnlyAdapter

Defined at [onkorag\development\local_cohort_handlers.py:77](C:/Users/radur/Desktop/onkorag/src/onkorag/development/local_cohort_handlers.py:77).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `VariantStructureAdapter`.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.cache`, `self.current_assembly`, `self.failures`, `self.memo`.

### Method `__init__`

```python
def __init__(self, cache)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cache = Path(cache)`
- `self.memo = {}`
- `self.failures = []`
- `self.current_assembly = None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `get`

```python
def get(self, url, params=None, text=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `key = hashlib.sha256((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()`
- `path = self.cache / (key + ('.txt' if text else '.json'))`
- Protected execution with handlers for (OSError, ValueError).

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
raw if text else json.loads(raw)
```


Explicitly raised exceptions:

```python
raise ValueError('local_reference_cache_missing_or_invalid') from None
```


#### Collaborators and side effects

`(url + json.dumps(params, sort_keys=True)).encode`, `ValueError`, `hashlib.sha256`, `hashlib.sha256((url + json.dumps(params, sort_keys=True)).encode()).hexdigest`, `identity.rsplit`, `json.dumps`, `json.loads`, `parsed.path.rsplit`, `path.is_file`, `path.read_text`, `self.failures.append`, `urlsplit`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `map_sequence`

```python
def map_sequence(self, variant, assembly)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `key = json.dumps([variant, assembly], sort_keys=True)`
- Conditional branch: `key not in self.memo`.
- `return self.memo[key]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.memo[key]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`json.dumps`, `len`, `super`, `super().map_sequence`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CacheOnlyAdapter"]
  C --> M0["__init__"]
  C --> M1["get"]
  C --> M2["map_sequence"]
```
