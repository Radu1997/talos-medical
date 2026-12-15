# onkorag\labs\sources.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\labs\sources.py](C:/Users/radur/Desktop/onkorag/src/onkorag/labs/sources.py)
Source SHA-256: `7932b6d406092f58dce29551e8d57d12293cb71b8e7776383a742232ab0bd07f`

## Module documentation

Lab source adapters and a source registry.

Only the local CSV adapter executes; credentialed and large public sources are
described in the registry with their access requirements so callers can decide
what to enable. No adapter fabricates values when a source is unavailable.

## CsvLabSource

Defined at [onkorag\labs\sources.py:25](C:/Users/radur/Desktop/onkorag/src/onkorag/labs/sources.py:25).

### Class documentation

Read a long-format lab CSV and normalize it.

Default columns: subject_id, display, value, unit, [loinc_code, time,
ref_low, ref_high, source]. ``display`` is the normalized key (see loinc.py).

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.column_map`, `self.path`.

### Method `__init__`

```python
def __init__(self, path, column_map=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.path = Path(path)`
- `self.column_map = column_map or {'subject_id': 'subject_id', 'display': 'display', 'value': 'value', 'unit': 'unit', 'code': 'loinc_code', 'time': 'time', 'low': 'ref_low', 'high': 'ref_high', 'source': 'source'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `available`

```python
def available(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.path.is_file()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.path.is_file()
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.path.is_file`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `fetch`

```python
def fetch(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not self.available()`.
- `rows = []`
- Context-managed execution: `self.path.open('r', encoding='utf-8', newline='')`.
- `return rows`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
rows
```


Explicitly raised exceptions:

```python
raise FileNotFoundError('lab CSV not found: ' + str(self.path))
```


#### Collaborators and side effects

`FileNotFoundError`, `csv.DictReader`, `rows.append`, `self._row`, `self.available`, `self.path.open`, `str`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_row`

```python
def _row(self, line)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `mapping = self.column_map`
- `subject_id = (line.get(mapping['subject_id']) or '').strip()`
- `display = (line.get(mapping['display']) or '').strip().lower()`
- `code = (line.get(mapping.get('code') or '') or '').strip()`
- Conditional branch: `not code`.
- Conditional branch: `not code or not display`.
- `value = _num(line.get(mapping['value']))`
- Conditional branch: `value is None`.
- `unit = (line.get(mapping['unit']) or '').strip()`
- Conditional branch: `not unit`.
- `return normalize_lab(subject_id, code, display, value, unit, effective_datetime=(line.get(mapping.get('time') or '') or '').strip(), reference_low=_num(line.get(mapping.get('low') or '')), reference_high=_num(line.get(mapping.get('high') or '')), source=(line.get(mapping.get('source') or '') or 'csv').strip())`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
normalize_lab(subject_id, code, display, value, unit, effective_datetime=(line.get(mapping.get('time') or '') or '').strip(), reference_low=_num(line.get(mapping.get('low') or '')), reference_high=_num(line.get(mapping.get('high') or '')), source=(line.get(mapping.get('source') or '') or 'csv').strip())
```


Explicitly raised exceptions:

```python
raise ValueError('missing code or display')
raise ValueError('missing numeric value')
```


#### Collaborators and side effects

`(line.get(mapping.get('code') or '') or '').strip`, `(line.get(mapping.get('source') or '') or 'csv').strip`, `(line.get(mapping.get('time') or '') or '').strip`, `(line.get(mapping['display']) or '').strip`, `(line.get(mapping['display']) or '').strip().lower`, `(line.get(mapping['subject_id']) or '').strip`, `(line.get(mapping['unit']) or '').strip`, `ValueError`, `_num`, `line.get`, `lookup`, `mapping.get`, `normalize_lab`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CsvLabSource"]
  C --> M0["__init__"]
  C --> M1["available"]
  C --> M2["fetch"]
  M2 --> M3
  M2 --> M1
  C --> M3["_row"]
```
