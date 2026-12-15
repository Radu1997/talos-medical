# onkorag\research\study_api.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\study_api.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/study_api.py)
Source SHA-256: `b44ecf76d7beedfc94716a7bf551f6598ada2cdf23ac69f3967b1cb7d48b3ffb`

## Module documentation

Local open-source research study API backed by SQLite; no account or API key.

The optional HTTP facade binds to loopback by default. It accepts protocols and
synthetic, schema-limited cohort rows only; it is not intended for PHI or public exposure.

## SQLiteStudyAPI

Defined at [onkorag\research\study_api.py:74](C:/Users/radur/Desktop/onkorag/src/onkorag/research/study_api.py:74).

### Class documentation

Minimal durable study/protocol/cohort API used by the research agent.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 9. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._anchor`, `self._memory_uri`, `self.database`.

### Method `__init__`

```python
def __init__(self, database: str | Path)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.database = str(database)`
- Conditional branch: `self.database != ':memory:'`.
- `self._memory_uri = 'file:onkorag-' + uuid.uuid4().hex + '?mode=memory&cache=shared'`
- `self._anchor = sqlite3.connect(self._memory_uri, uri=True) if self.database == ':memory:' else None`
- Context-managed execution: `self._connect()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `Path(self.database).parent.mkdir`, `conn.execute`, `self._connect`, `sqlite3.connect`, `str`, `uuid.uuid4`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_connect`

```python
def _connect(self)
```

Decorators: `contextmanager`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `conn = sqlite3.connect(self._memory_uri if self._anchor is not None else self.database, uri=self._anchor is not None, timeout=30)`
- `conn.row_factory = sqlite3.Row`
- `conn.execute('PRAGMA foreign_keys = ON')`
- Protected execution with handlers for .

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`conn.close`, `conn.execute`, `sqlite3.connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `close`

```python
def close(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self._anchor is not None`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self._anchor.close`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `create_study`

```python
def create_study(self, protocol: dict) -> str
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not isinstance(protocol, dict) or not protocol.get('protocol_id') or (not protocol.get('dataset_hash'))`.
- `study_id = 'S-' + uuid.uuid4().hex[:16]`
- `created = datetime.now(timezone.utc).isoformat()`
- Context-managed execution: `self._connect()`.
- `return study_id`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
study_id
```


Explicitly raised exceptions:

```python
raise ValueError('Protocol requires protocol_id and dataset_hash')
```


#### Collaborators and side effects

`ValueError`, `conn.execute`, `datetime.now`, `datetime.now(timezone.utc).isoformat`, `isinstance`, `json.dumps`, `protocol.get`, `self._connect`, `uuid.uuid4`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `add_records`

```python
def add_records(self, study_id: str, rows: list[dict]) -> int
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not isinstance(rows, list) or not rows`.
- Iteration: `row` over `rows`.
- Context-managed execution: `self._connect()`.
- `return len(rows)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
len(rows)
```


Explicitly raised exceptions:

```python
raise ValueError('At least one synthetic study record is required')
raise KeyError('Unknown study')
```


#### Collaborators and side effects

`KeyError`, `ValueError`, `conn.execute`, `conn.execute('SELECT 1 FROM studies WHERE study_id=?', (study_id,)).fetchone`, `conn.executemany`, `isinstance`, `json.dumps`, `len`, `self._connect`, `str`, `validate_record`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `get_study`

```python
def get_study(self, study_id: str) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self._connect()`.
- `return {'study_id': row['study_id'], 'protocol': json.loads(row['protocol']), 'created_at': row['created_at'], 'record_count': count}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'study_id': row['study_id'], 'protocol': json.loads(row['protocol']), 'created_at': row['created_at'], 'record_count': count}
```


Explicitly raised exceptions:

```python
raise KeyError('Unknown study')
```


#### Collaborators and side effects

`KeyError`, `conn.execute`, `conn.execute('SELECT COUNT(*) FROM study_records WHERE study_id=?', (study_id,)).fetchone`, `conn.execute('SELECT study_id, protocol, created_at FROM studies WHERE study_id=?', (study_id,)).fetchone`, `json.loads`, `self._connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `get_records`

```python
def get_records(self, study_id: str) -> list[dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Context-managed execution: `self._connect()`.
- `return [json.loads(row['data']) for row in rows]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
[json.loads(row['data']) for row in rows]
```


Explicitly raised exceptions:

```python
raise KeyError('Unknown study')
```


#### Collaborators and side effects

`KeyError`, `conn.execute`, `conn.execute('SELECT 1 FROM studies WHERE study_id=?', (study_id,)).fetchone`, `conn.execute('SELECT data FROM study_records WHERE study_id=? ORDER BY record_id', (study_id,)).fetchall`, `json.loads`, `self._connect`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_save_result`

```python
def _save_result(self, result)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `result['execution_id'] = 'E-' + uuid.uuid4().hex`
- Context-managed execution: `self._connect()`.
- `return result`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

```python
raise RuntimeError('Study data changed during execution; rerun on a stable snapshot')
```


#### Collaborators and side effects

`RuntimeError`, `conn.execute`, `conn.execute('SELECT data FROM study_records WHERE study_id=? ORDER BY record_id', (result['study_id'],)).fetchall`, `hashlib.sha256`, `hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest`, `json.dumps`, `json.dumps(rows, sort_keys=True).encode`, `json.loads`, `result.get`, `self._connect`, `uuid.uuid4`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `execute_field_study`

```python
def execute_field_study(self, study_id: str, min_cell_size: int=5) -> dict
```

Decorators: none.

Execute a whitelisted, registered descriptive contrast; never model-written SQL.

#### Implementation behavior

- `from onkorag.research.scientific_method import _wilson`
- Conditional branch: `not isinstance(min_cell_size, int) or min_cell_size < 1`.
- `study = self.get_study(study_id)`
- `spec = study['protocol'].get('execution')`
- `legacy = spec is None`
- `spec = spec or {'exposure': 'biomarker_match', 'outcome': 'field_populated', 'analysis': 'descriptive_binary'}`
- `allowed_exposures = {'biomarker_match', 'treatment_exposed'}`
- `allowed_outcomes = {'field_populated', 'response_observed', 'toxicity_observed'}`
- `result = {'study_id': study_id, 'protocol_id': study['protocol']['protocol_id'], 'source_type': 'executed_sqlite_study', 'execution_spec': spec, 'legacy_field_audit': legacy, 'hypothesis_verdict': 'not_testable', 'clinical_hypothesis_verdict': 'not_established_by_descriptive_association', 'endpoint': spec.get('outcome'), 'executed_at': None, 'citable': False}`
- Conditional branch: `not isinstance(spec.get('exposure'), str) or not isinstance(spec.get('outcome'), str) or spec.get('exposure') not in allowed_exposures or (spec.get('outcome') not in allowed_outcomes) or (spec.get('analysis') != 'descriptive_binary')`.
- `clinical = spec['outcome'] != 'field_populated'`
- Conditional branch: `not clinical`.
- `horizon = spec.get('followup_days')`
- Conditional branch: `clinical and (not isinstance(horizon, int) or isinstance(horizon, bool) or horizon <= 0)`.
- `rows = self.get_records(study_id)`
- `accepted = []`
- `excluded = {}`
- `seen = set()`
- `def reject(reason):     excluded[reason] = excluded.get(reason, 0) + 1`
- `from collections import Counter`
- `counts = Counter((r.get('patient_key', r['synthetic_case_key']) for r in rows))`
- Iteration: `row` over `rows`.
- `sql = 'SELECT CAST(json_extract(data, ?) AS INTEGER) AS arm,\n            COUNT(*) AS n, SUM(CAST(json_extract(data, ?) AS INTEGER)) AS successes\n            FROM study_records WHERE study_id=? AND record_id IN (SELECT value FROM json_each(?))\n            GROUP BY arm'`
- Context-managed execution: `self._connect()`.
- `counts = {r['arm']: (r['successes'], r['n']) for r in groups}`
- `a, na = counts.get(1, (0, 0))`
- `b, nb = counts.get(0, (0, 0))`
- `adequate = min(na, nb) >= min_cell_size`
- `wa, wb = (_wilson(a, na), _wilson(b, nb)) if adequate else (None, None)`
- `passage = f"SQLite descriptive study of {spec['outcome']}: {a}/{na} exposed and {b}/{nb} comparator patients; rate difference {a / na - b / nb:.4f}. Descriptive only; not clinical evidence." if adequate else 'Insufficient independent patients with valid observations in both arms; no effect estimate is available.'`
- `result.update(hypothesis_verdict='descriptive_only' if adequate else 'insufficient_data', matched_n=na, comparator_n=nb, matched_successes=int(a), comparator_successes=int(b), excluded_missing_endpoint_or_group=len(rows) - len(accepted), exclusions=excluded, matched_rate=a / na if adequate else None, comparator_rate=b / nb if adequate else None, matched_wilson_95=wa, comparator_wilson_95=wb, rate_difference=a / na - b / nb if adequate else None, rate_difference_interval=[wa[0] - wb[1], wa[1] - wb[0]] if adequate else None, executed_at=datetime.now(timezone.utc).isoformat(), citable=adequate, evidence_passage=passage, analysis_unit='patient', record_hash=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(), protocol_hash=hashlib.sha256(json.dumps(study['protocol'], sort_keys=True).encode()).hexdigest(), required_for_drug_hypothesis=['dated exposure and comparator', 'measured response/toxicity or survival with censoring', 'prespecified estimand', 'confounding and selection-bias controls', 'independent validation'], interpretation='Descriptive association only; field presence is a documentation endpoint, never drug efficacy or survival.', selection_bias='Selected cohort; not a randomized treatment comparison', multiple_testing='Exploratory; no confirmatory significance claim')`
- `eq = study['protocol'].get('equivalence')`
- Conditional branch: `eq`.
- `return self._save_result(result)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._save_result(result)
```


Explicitly raised exceptions:

```python
raise ValueError('min_cell_size must be positive')
raise ValueError()
```


#### Collaborators and side effects

`'$.{0}'.format`, `Counter`, `ValueError`, `_wilson`, `accepted.append`, `all`, `conn.execute`, `conn.execute(sql, ('$.{0}'.format(spec['exposure']), '$.{0}'.format(spec['outcome']), study_id, json.dumps(accepted))).fetchall`, `counts.get`, `datetime.fromisoformat`, `datetime.now`, `datetime.now(timezone.utc).isoformat`, `eq.get`, `equivalence_test`, `hashlib.sha256`, `hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest`, `hashlib.sha256(json.dumps(study['protocol'], sort_keys=True).encode()).hexdigest`, `int`, `isinstance`, `json.dumps`, `json.dumps(rows, sort_keys=True).encode`, `json.dumps(study['protocol'], sort_keys=True).encode`, `len`, `min`, `r.get`, `reject`, `result.update`, `row.get`, `row['endpoint_date'].replace`, `row['index_date'].replace`, `self._connect`, `self._save_result`, `self.get_records`, `self.get_study`, `set`, `spec.get`, `str`, `study['protocol'].get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["SQLiteStudyAPI"]
  C --> M0["__init__"]
  M0 --> M1
  C --> M1["_connect"]
  C --> M2["close"]
  C --> M3["create_study"]
  M3 --> M1
  C --> M4["add_records"]
  M4 --> M1
  C --> M5["get_study"]
  M5 --> M1
  C --> M6["get_records"]
  M6 --> M1
  C --> M7["_save_result"]
  M7 --> M1
  C --> M8["execute_field_study"]
  M8 --> M1
  M8 --> M7
  M8 --> M6
  M8 --> M5
```

## StudyAPIHandler

Defined at [onkorag\research\study_api.py:376](C:/Users/radur/Desktop/onkorag/src/onkorag/research/study_api.py:376).

### Class documentation

Loopback REST facade: POST /v1/studies, POST records, GET studies/records.

Inheritance: `BaseHTTPRequestHandler`.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
store: SQLiteStudyAPI | None = None
```


Instance attributes assigned directly in this class: none detected.

### Method `_respond`

```python
def _respond(self, status: int, payload: dict)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')`
- `self.send_response(status)`
- `self.send_header('Content-Type', 'application/json; charset=utf-8')`
- `self.send_header('Content-Length', str(len(raw)))`
- `self.end_headers()`
- `self.wfile.write(raw)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`json.dumps`, `json.dumps(payload, ensure_ascii=False).encode`, `len`, `self.end_headers`, `self.send_header`, `self.send_response`, `self.wfile.write`, `str`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_body`

```python
def _body(self) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `length = int(self.headers.get('Content-Length', '0'))`
- Conditional branch: `length <= 0 or length > 2000000`.
- `return json.loads(self.rfile.read(length))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
json.loads(self.rfile.read(length))
```


Explicitly raised exceptions:

```python
raise ValueError('Request body size must be between 1 byte and 2 MB')
```


#### Collaborators and side effects

`ValueError`, `int`, `json.loads`, `self.headers.get`, `self.rfile.read`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `do_POST`

```python
def do_POST(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.store is None`.
- Protected execution with handlers for KeyError, (ValueError, json.JSONDecodeError).

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._respond(503, {'error': 'study store unavailable'})
self._respond(201, {'study_id': study_id})
self._respond(201, {'study_id': path[3], 'record_count': count})
self._respond(404, {'error': 'not found'})
self._respond(404, {'error': 'study not found'})
self._respond(400, {'error': str(exc)})
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`body.get`, `len`, `self._body`, `self._respond`, `self.store.add_records`, `self.store.create_study`, `str`, `urlparse`, `urlparse(self.path).path.rstrip`, `urlparse(self.path).path.rstrip('/').split`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `do_GET`

```python
def do_GET(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.store is None`.
- `path = urlparse(self.path).path.rstrip('/').split('/')`
- Protected execution with handlers for KeyError.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self._respond(503, {'error': 'study store unavailable'})
self._respond(200, self.store.get_study(path[3]))
self._respond(200, {'records': self.store.get_records(path[3])})
self._respond(404, {'error': 'not found'})
self._respond(404, {'error': 'study not found'})
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`len`, `self._respond`, `self.store.get_records`, `self.store.get_study`, `urlparse`, `urlparse(self.path).path.rstrip`, `urlparse(self.path).path.rstrip('/').split`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `log_message`

```python
def log_message(self, fmt, *args)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["StudyAPIHandler"]
  C --> M0["_respond"]
  C --> M1["_body"]
  C --> M2["do_POST"]
  M2 --> M1
  M2 --> M0
  C --> M3["do_GET"]
  M3 --> M0
  C --> M4["log_message"]
```
