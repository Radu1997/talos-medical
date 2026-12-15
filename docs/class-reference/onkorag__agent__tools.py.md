# onkorag\agent\tools.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\agent\tools.py](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py)
Source SHA-256: `f107aab7f61e5225d7ff92cf4eb7f520df4b39baf849389c505a92fcbbd1fc69`

## Module documentation

APIs the agent may call. The LLM selects among the tools that are *available*; a tool is only
offered if its backend is configured and its host passes the egress policy.

Every tool returns Evidence items with stable ids; claims may only cite ids that a tool returned
inside the same subtree of the prompt tree.

## Evidence

Defined at [onkorag\agent\tools.py:26](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:26).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
id: str
source: str
text: str
therapy_codes: tuple[str, ...] = ()
source_type: str = 'public_reference'
source_date: str | None = None
evidence_level: str | None = None
population_match: str = 'unknown'
entity: str = '*'
histology: tuple[str, ...] = ()
stages: tuple[str, ...] = ()
biomarkers: tuple[str, ...] = ()
retrieval_score: float | None = None
evidence_quality: str | None = None
treatment_line: str | None = None
required_criteria: tuple[dict, ...] = ()
exclusionary_criteria: tuple[dict, ...] = ()
regimen: dict | None = None
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Evidence"]
```

## ToolResult

Defined at [onkorag\agent\tools.py:48](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:48).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
ok: bool
evidence: list[Evidence] = field(default_factory=list)
message: str = ''
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ToolResult"]
```

## Tool

Defined at [onkorag\agent\tools.py:54](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:54).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name: str = ''
description: str = ''
params: dict[str, str] = {}
required: tuple[str, ...] = ()
```


Instance attributes assigned directly in this class: none detected.

### Method `available`

```python
def available(self) -> bool
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return True`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
True
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `spec`

```python
def spec(self) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return {'name': self.name, 'description': self.description, 'params': self.params, 'required': list(self.required)}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'name': self.name, 'description': self.description, 'params': self.params, 'required': list(self.required)}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`list`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `validate`

```python
def validate(self, args: dict) -> str | None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not isinstance(args, dict)`.
- `missing = [r for r in self.required if r not in args]`
- Conditional branch: `missing`.
- `unknown = [k for k in args if k not in self.params]`
- `return f'unknown args: {unknown}' if unknown else None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
'args must be an object'
f'missing args: {missing}'
f'unknown args: {unknown}' if unknown else None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`isinstance`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, args: dict) -> ToolResult
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `raise NotImplementedError`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise NotImplementedError
```


#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Tool"]
  C --> M0["available"]
  C --> M1["spec"]
  C --> M2["validate"]
  C --> M3["run"]
```

## GuidelineSearch

Defined at [onkorag\agent\tools.py:84](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:84).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `Tool`.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'guideline_search'
description = 'Metadata-filtered lexical/semantic search (when embeddings are configured), reranked for evidence level, match, and recency. Supports tumor, histology, stage, biomarker, source type, and date filters.'
params = {'query': 'str', 'entity': 'str', 'therapy_code': 'str', 'histology': 'str', 'stage': 'str', 'biomarker': 'str', 'not_after': 'str', 'source_types': 'str', 'k': 'int'}
required = ('query',)
FAMILY_ENTITIES = {'breast': {'C50'}, 'lung': {'C34'}, 'brain': {'C71'}, 'colon': {'C18', 'C19'}, 'rectal': {'C20'}, 'prostate': {'C61'}, 'melanoma': {'C43'}, 'peritoneal': {'C48', 'C56'}}
```


Instance attributes assigned directly in this class: `self.public_records`, `self.r`.

### Method `__init__`

```python
def __init__(self, retriever: BM25Retriever, public_records: list[dict] | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.r = retriever`
- `self.public_records = list(public_records or [])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`list`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `from_jsonl`

```python
def from_jsonl(cls, retriever: BM25Retriever, path: str | None)
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not path`.
- `rows = []`
- Context-managed execution: `open(path, encoding='utf-8')`.
- `return cls(retriever, rows)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
cls(retriever)
cls(retriever, rows)
```


Explicitly raised exceptions:

```python
raise ValueError(f'Invalid public evidence record on line {line_no}')
```


#### Collaborators and side effects

`ValueError`, `cls`, `enumerate`, `isinstance`, `json.loads`, `line.strip`, `open`, `row.get`, `rows.append`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, args)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `context = {k: args[k] for k in ('entity', 'histology', 'stage', 'biomarker', 'not_after') if args.get(k)}`
- Conditional branch: `args.get('source_types')`.
- `requested = max(1, int(args.get('k', 3)))`
- `hits = self.r.search(args['query'], k=max(requested * 4, requested), entity=args.get('entity'), therapy_code=args.get('therapy_code'), context=context)`
- `def evidence_quality(chunk, relevance):     quality = {'guideline': 0.18, 'clinical_study': 0.1}.get(chunk.source_type, -0.12)     match = {'exact': 0.12, 'matched_entity_stage': 0.1, 'matched_entity': 0.06, 'unknown': 0.0}.get(chunk.population_match, 0.0)     pub_year = (chunk.publication_date or '')[:4]     age_penalty = 0.0     if pub_year.isdigit():         age_penalty = min(0.12, max(0, date.today().year - int(pub_year)) * 0.008)     return float(relevance) + quality + match - age_penalty`
- `ranked = sorted(hits, key=lambda pair: evidence_quality(pair[0], pair[1]), reverse=True)[:requested]`
- `ev = [Evidence(c.id, c.source, c.text, c.therapy_codes, c.source_type, c.publication_date, c.evidence_level, c.population_match, c.entity, c.histology, c.stages, c.biomarkers, evidence_quality(c, score), c.evidence_quality, c.treatment_line, c.required_criteria, c.exclusionary_criteria, c.regimen) for c, score in ranked]`
- Conditional branch: `self.public_records`.
- `return ToolResult(True, ev, f'{len(ev)} chunks')`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
ToolResult(True, ev, f'{len(ev)} chunks')
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Evidence`, `ToolResult`, `any`, `args.get`, `args['query'].casefold`, `args['source_types'].split`, `best_by_id.values`, `combined.extend`, `context.get`, `date.fromisoformat`, `datetime.strptime`, `datetime.strptime(row['source_date'], '%b %d, %Y').date`, `evidence_quality`, `extra_text.strip`, `extras.append`, `float`, `int`, `json.loads`, `len`, `marker_state`, `max`, `parsed.get`, `passage.casefold`, `raw_entity.split`, `re.findall`, `re.search`, `requirements.get`, `row.get`, `self.FAMILY_ENTITIES.get`, `self.r.search`, `set`, `sorted`, `str`, `str(args.get('biomarker', '')).casefold`, `str(args.get('entity', '')).upper`, `str(parsed.get('ingredient_query', '')).casefold`, `str(row.get('family', '')).casefold`, `supplemental.append`, `x.strip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["GuidelineSearch"]
  C --> M0["__init__"]
  C --> M1["from_jsonl"]
  C --> M2["run"]
```

## ActionabilityLookup

Defined at [onkorag\agent\tools.py:328](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:328).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `Tool`.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'actionability_lookup'
description = 'Curated gene/alteration actionability table (CIViC/OncoKB-style levels) for an entity.'
params = {'gene': 'str', 'alteration': 'str', 'entity': 'str'}
required = ('gene',)
```


Instance attributes assigned directly in this class: `self.rules`.

### Method `__init__`

```python
def __init__(self, rules: list[ActionabilityRule])
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.rules = rules`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, args)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `gene, alt, ent = (args['gene'], (args.get('alteration') or '').replace('p.', ''), args.get('entity'))`
- `hits = [r for r in self.rules if r.gene == gene and (not ent or r.entity in ('*', ent)) and (not alt or re.search(r.alteration, alt))]`
- `hits.sort(key=lambda r: -LEVELS.get(r.level, 0))`
- `ev = [Evidence(f'rule:{r.gene}:{r.alteration}:{r.entity}', 'local actionability table', f'{r.gene} {r.alteration} in {r.entity} is actionable with {r.drug_class} targeted therapy at evidence level {r.level}.', (r.therapy_code,), 'public_reference', None, r.level, 'unknown', r.entity) for r in hits]`
- `return ToolResult(True, ev, 'no curated evidence' if not ev else f'{len(ev)} rules')`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
ToolResult(True, ev, 'no curated evidence' if not ev else f'{len(ev)} rules')
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(args.get('alteration') or '').replace`, `Evidence`, `ToolResult`, `args.get`, `hits.sort`, `len`, `re.search`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ActionabilityLookup"]
  C --> M0["__init__"]
  C --> M1["run"]
```

## CohortStats

Defined at [onkorag\agent\tools.py:365](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:365).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `Tool`.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'cohort_stats'
description = 'Distribution of first-line therapy combinations among reference-cohort cases with the same entity and stage group. Describes past practice, not best practice.'
params = {'entity': 'str', 'stage': 'str'}
required = ('entity',)
```


Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, cases: list[PatientCase], cohort_name: str, min_n: int=10)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cases, self.cohort, self.min_n = ([c for c in cases if c.board_label], cohort_name, min_n)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_group`

```python
def _group(stage: str | None) -> str
```

Decorators: `staticmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `m = re.match('(IV|III|II|I|0)', (stage or '').upper())`
- `return m.group(1) if m else '?'`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
m.group(1) if m else '?'
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(stage or '').upper`, `m.group`, `re.match`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, args)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `ent, grp = (args['entity'], self._group(args.get('stage')))`
- `sel = [c for c in self.cases if c.entity == ent and (grp == '?' or self._group(c.uicc_stage) == grp)]`
- Conditional branch: `len(sel) < self.min_n`.
- `cnt = Counter((c.board_label for c in sel)).most_common(4)`
- `parts = ', '.join((f'{lab} {100 * k / len(sel):.0f}%' for lab, k in cnt))`
- `codes = tuple(sorted({x for lab, _ in cnt for x in lab.split('+')}))`
- `return ToolResult(True, [Evidence(f'cohort:{self.cohort}:{ent}:{grp}', f'{self.cohort} cohort statistics', f'In the {self.cohort} cohort, {ent} stage {grp} cases (n={len(sel)}) received {parts}.', codes, 'observed_treatment', None, 'descriptive_cohort_frequency', 'matched_entity_stage', ent, (), (grp,) if grp != '?' else (), ())])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
ToolResult(True, [], f'fewer than {self.min_n} cases')
ToolResult(True, [Evidence(f'cohort:{self.cohort}:{ent}:{grp}', f'{self.cohort} cohort statistics', f'In the {self.cohort} cohort, {ent} stage {grp} cases (n={len(sel)}) received {parts}.', codes, 'observed_treatment', None, 'descriptive_cohort_frequency', 'matched_entity_stage', ent, (), (grp,) if grp != '?' else (), ())])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`', '.join`, `Counter`, `Counter((c.board_label for c in sel)).most_common`, `Evidence`, `ToolResult`, `args.get`, `lab.split`, `len`, `self._group`, `sorted`, `tuple`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CohortStats"]
  C --> M0["__init__"]
  C --> M1["_group"]
  C --> M2["run"]
  M2 --> M1
```

## TrialSearch

Defined at [onkorag\agent\tools.py:411](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:411).

### Class documentation

ClinicalTrials.gov API v2. External host: only offered if allow-listed.
The query contains disease + gene terms derived from the case (no identifiers).

Inheritance: `Tool`.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'trial_search'
description = 'Search recruiting trials on ClinicalTrials.gov by condition and term (e.g. gene + alteration).'
params = {'condition': 'str', 'term': 'str', 'k': 'int'}
required = ('condition',)
URL = 'https://clinicaltrials.gov/api/v2/studies'
```


Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, egress: EgressPolicy, session: requests.Session | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.egress, self.s = (egress, session or requests.Session())`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`requests.Session`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `available`

```python
def available(self) -> bool
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Protected execution with handlers for EgressBlocked.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
True
False
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.egress.check`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, args)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.egress.check(self.URL)`
- `r = self.s.get(self.URL, timeout=30, params={'query.cond': args['condition'], 'query.term': args.get('term', ''), 'filter.overallStatus': 'RECRUITING', 'pageSize': int(args.get('k', 3)), 'format': 'json'})`
- `r.raise_for_status()`
- `ev = []`
- Iteration: `st` over `r.json().get('studies', [])`.
- `return ToolResult(True, ev, f'{len(ev)} trials')`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
ToolResult(True, ev, f'{len(ev)} trials')
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Evidence`, `ToolResult`, `args.get`, `ev.append`, `int`, `len`, `p.get`, `p.get('identificationModule', {}).get`, `p.get('statusModule', {}).get`, `r.json`, `r.json().get`, `r.raise_for_status`, `self.egress.check`, `self.s.get`, `st.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["TrialSearch"]
  C --> M0["__init__"]
  C --> M1["available"]
  C --> M2["run"]
```

## VariantEffect

Defined at [onkorag\agent\tools.py:467](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:467).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `Tool`.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
name = 'variant_effect'
description = 'Protein-LM masked-marginal score for a missense variant (negative = likely damaging).'
params = {'gene': 'str', 'hgvs_p': 'str'}
required = ('gene', 'hgvs_p')
```


Instance attributes assigned directly in this class: `self.scorer`.

### Method `__init__`

```python
def __init__(self, scorer: Callable | None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.scorer = scorer`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `available`

```python
def available(self) -> bool
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return self.scorer is not None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.scorer is not None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, args)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from onkorag.core.domain import Variant`
- `s = self.scorer(Variant(gene=args['gene'], hgvs_p=args['hgvs_p']))`
- Conditional branch: `s is None`.
- `return ToolResult(True, [Evidence(f"esm:{args['gene']}:{args['hgvs_p']}", 'protein language model', f"{args['gene']} {args['hgvs_p']} has masked-marginal score {s:.2f}.")])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
ToolResult(True, [], 'not scorable (non-missense or transcript mismatch)')
ToolResult(True, [Evidence(f"esm:{args['gene']}:{args['hgvs_p']}", 'protein language model', f"{args['gene']} {args['hgvs_p']} has masked-marginal score {s:.2f}.")])
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Evidence`, `ToolResult`, `Variant`, `self.scorer`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["VariantEffect"]
  C --> M0["__init__"]
  C --> M1["available"]
  C --> M2["run"]
```

## ToolRegistry

Defined at [onkorag\agent\tools.py:497](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/tools.py:497).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.offline`, `self.tools`.

### Method `__init__`

```python
def __init__(self, tools: list[Tool])
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.tools = {t.name: t for t in tools if t.available()}`
- `self.offline = sorted((t.name for t in tools if not t.available()))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`sorted`, `t.available`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `specs`

```python
def specs(self) -> list[dict]
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return [t.spec() for t in self.tools.values()]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
[t.spec() for t in self.tools.values()]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.tools.values`, `t.spec`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `call`

```python
def call(self, name: str, args: dict) -> ToolResult
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `t = self.tools.get(name)`
- Conditional branch: `t is None`.
- `err = t.validate(args)`
- Conditional branch: `err`.
- Protected execution with handlers for Exception.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
ToolResult(False, [], f"tool '{name}' not available; choose from {sorted(self.tools)}")
ToolResult(False, [], err)
t.run(args)
ToolResult(False, [], f'{type(e).__name__}: {e}')
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`ToolResult`, `self.tools.get`, `sorted`, `t.run`, `t.validate`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ToolRegistry"]
  C --> M0["__init__"]
  C --> M1["specs"]
  C --> M2["call"]
```
