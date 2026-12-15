# onkorag\agent\plan.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\agent\plan.py](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/plan.py)
Source SHA-256: `d4ff0cb459cc20caa385424e1302cdc0ad671e18d1894e5bcd0499642b777097`

## Module documentation

Treatment-plan draft produced by the agent, and its FHIR CarePlan rendering.

## PlanOption

Defined at [onkorag\agent\plan.py:16](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/plan.py:16).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
therapy: str
rank: int
probability: float
claims: list[KeptClaim] = field(default_factory=list)
note: str = ''
clinician_review_required: bool = True
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PlanOption"]
```

## TreatmentPlan

Defined at [onkorag\agent\plan.py:26](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/plan.py:26).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
pseudonym: str
entity: str
status: str
defer_reason: str | None
options: list[PlanOption]
alpha_treatment: float
alpha_claims: float
group_conditional: bool
claim_threshold: float
guarantee: str
conformal_set: list[str] = field(default_factory=list)
dropped_options: list[str] = field(default_factory=list)
claims_dropped: int = 0
open_questions: list[str] = field(default_factory=list)
research_hypotheses: list[str] = field(default_factory=list)
unhandled_profiles: list[str] = field(default_factory=list)
prompt_tree: list[dict] = field(default_factory=list)
tool_calls: list[dict] = field(default_factory=list)
disclaimer: str = DISCLAIMER
evidence: dict[str, dict] = field(default_factory=dict)
claim_mode: str = 'uncalibrated_abstain'
claim_candidates: list[dict] = field(default_factory=list)
claim_scorer: dict = field(default_factory=dict)
radiotherapy: dict = field(default_factory=dict)
chemotherapy: dict = field(default_factory=dict)
field_results: dict[str, dict] = field(default_factory=dict)
research_studies: dict = field(default_factory=dict)
```


Instance attributes assigned directly in this class: none detected.

### Method `to_dict`

```python
def to_dict(self) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return asdict(self)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
asdict(self)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`asdict`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `to_fhir`

```python
def to_fhir(self, therapy_system: str='urn:onkorag:obds-therapieart') -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `acts = []`
- `contained_resources = []`
- `option_groups = []`
- Conditional branch: `self.status == 'draft'`.
- `notes = [{'text': DISCLAIMER}, {'text': f'Evidence handling: {self.claim_mode}'}]`
- Conditional branch: `self.status == 'draft'`.
- Conditional branch: `self.radiotherapy and self.radiotherapy.get('status') != 'not_indicated'`.
- Conditional branch: `self.defer_reason`.
- Iteration: `study` over `self.research_studies.get('studies', [])`.
- Conditional branch: `self.chemotherapy and self.chemotherapy.get('status') != 'not_indicated'`.
- Iteration: `option` over `self.options`.
- `notes += [{'text': f'RESEARCH ONLY: {h}'} for h in self.research_hypotheses]`
- `notes += [{'text': f'Open question: {q}'} for q in self.open_questions]`
- Iteration: `(path, result)` over `self.field_results.items()`.
- `cited = sorted({cid for o in self.options for c in o.claims for cid in c.citations})`
- `documents = [{'resourceType': 'DocumentReference', 'id': f'source-{i}', 'status': 'current', 'description': f"[{cid}] {self.evidence.get(cid, {}).get('source', cid)}", 'content': [{'attachment': {'contentType': 'text/plain', 'title': self.evidence.get(cid, {}).get('source', cid), 'data': base64.b64encode(self.evidence.get(cid, {}).get('text', '').encode()).decode()}}]} for i, cid in enumerate(cited)]`
- Conditional branch: `self.radiotherapy.get('plan')`.
- `careplan = {'resourceType': 'CarePlan', 'meta': {'profile': [PROFILE_URL]}, 'status': 'draft', 'intent': 'proposal', 'created': __import__('datetime').date.today().isoformat(), 'title': 'Molecular tumour board treatment proposal', 'category': [{'coding': [{'system': 'urn:onkorag:careplan-category', 'code': 'MTB'}]}], 'contained': contained_resources + documents, 'supportingInfo': [{'reference': f"#{d['id']}"} for d in documents], 'subject': {'identifier': {'system': 'urn:onkorag:pseudonym', 'value': self.pseudonym}}, 'activity': acts, 'note': notes}`
- `scalar_fields = {'id', 'implicitRules', 'language', 'title', 'description', 'created'}`
- `object_fields = {'meta', 'subject', 'encounter', 'period', 'author', 'contributor', 'careTeam', 'basedOn', 'replaces', 'partOf'}`
- `array_fields = {'extension', 'modifierExtension', 'identifier', 'instantiatesCanonical', 'instantiatesUri', 'category', 'addresses', 'supportingInfo', 'goal'}`
- Iteration: `(path, result)` over `self.field_results.items()`.
- `careplan['resourceType'] = 'CarePlan'`
- `careplan.setdefault('meta', {})['profile'] = [PROFILE_URL]`
- `careplan['activity'] = acts`
- `careplan['note'] = notes`
- `return careplan`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
careplan
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`', '.join`, `__import__`, `__import__('datetime').date.today`, `__import__('datetime').date.today().isoformat`, `acts.append`, `base64.b64encode`, `base64.b64encode(json.dumps(self.radiotherapy['plan']).encode()).decode`, `base64.b64encode(self.evidence.get(cid, {}).get('text', '').encode()).decode`, `c.get`, `careplan.setdefault`, `contained_resources.append`, `deepcopy`, `documents.append`, `dose.get`, `dose_row.get`, `enumerate`, `evidence.get`, `extensions.append`, `isinstance`, `item.get`, `item['therapy'].split`, `json.dumps`, `json.dumps(self.radiotherapy['plan']).encode`, `len`, `med_row.get`, `notes.append`, `option_groups.append`, `path.removeprefix`, `path.startswith`, `result.get`, `self.chemotherapy.get`, `self.evidence.get`, `self.evidence.get(cid, {}).get`, `self.evidence.get(cid, {}).get('text', '').encode`, `self.field_results.get`, `self.field_results.items`, `self.radiotherapy.get`, `self.research_studies.get`, `sorted`, `str`, `study.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["TreatmentPlan"]
  C --> M0["to_dict"]
  C --> M1["to_fhir"]
```
