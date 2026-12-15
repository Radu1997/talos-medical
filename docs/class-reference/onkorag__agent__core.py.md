# onkorag\agent\core.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\agent\core.py](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/core.py)
Source SHA-256: `72bb64676074d339da46c274e0c4a96a3176f3a94b3ce8ab77d372eb8b1394aa`

## Module documentation

RecursiveAgent: FHIR Bundle -> recursive RAG evidence gathering -> parent-first, fieldwise
MTB CarePlan completion -> citation validation -> deterministic FHIR assembly.

Statistical contract (see docs/AGENT.md):
  C(X) from split conformal:      P(Y in C(X)) >= 1 - a_T
  claim filter tau:               P(all retained claims supported) >= 1 - a_C
  union bound:                    P(both) >= 1 - a_T - a_C
The validator enforces options == C(X) (adds missing members, drops extra proposals), so the
LLM cannot break the first guarantee. The second holds only if tau was calibrated on THIS agent
(same prompts, tools, LLM, budget); any change requires re-calibration.

## AgentBudget

Defined at [onkorag\agent\core.py:42](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/core.py:42).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
max_depth: int = 2
max_nodes: int = 40
max_tool_calls: int = 60
max_steps_per_node: int = 3
max_subprompts: int = 2
max_seed_priority: int = 1
compact_prompts: bool = False
max_evidence_extractions: int = 8
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["AgentBudget"]
```

## Node

Defined at [onkorag\agent\core.py:54](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/core.py:54).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
id: int
prompt: str
depth: int
role: str
parent: int | None
evidence: dict[str, Evidence] = field(default_factory=dict)
claims: list[dict] = field(default_factory=list)
children: list[int] = field(default_factory=list)
status: str = 'open'
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Node"]
```

## _Run

Defined at [onkorag\agent\core.py:67](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/core.py:67).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
case_json: dict
nodes: list[Node] = field(default_factory=list)
asked: set[str] = field(default_factory=set)
tool_log: list[dict] = field(default_factory=list)
open_questions: list[str] = field(default_factory=list)
candidates: list[dict] = field(default_factory=list)
initial_evidence: dict[str, Evidence] = field(default_factory=dict)
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["_Run"]
```

## Draft

Defined at [onkorag\agent\core.py:94](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/core.py:94).

### Class documentation

Everything before the claim filter (used for calibration and for the final plan).

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
case_pseudonym: str
entity: str
labels: list[str]
probs: dict[str, float]
group_conditional: bool
status: str
defer_reason: str | None
options: list[dict]
dropped: list[str]
run: _Run
unhandled: list[str]
research: list[str]
field_results: dict[str, dict] = field(default_factory=dict)
research_studies: dict = field(default_factory=dict)
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Draft"]
```

## RecursiveAgent

Defined at [onkorag\agent\core.py:113](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/core.py:113).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 9. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.audit`, `self.b`, `self.chemo_care`, `self.extractive_only`, `self.mock_mode`, `self.prefetch`, `self.research_workflow`, `self.rt_care`.

### Method `__init__`

```python
def __init__(self, pipeline: OncoPipeline, tools: ToolRegistry, llm: LLM, pseudonymizer: Pseudonymizer, budget: AgentBudget | None=None, audit: AuditLog | None=None, extractive_only: bool=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.pipe, self.tools, self.llm, self.pseudo = (pipeline, tools, llm, pseudonymizer)`
- `self.b = budget or AgentBudget()`
- `self.audit = audit`
- `self.extractive_only = extractive_only`
- `self.prefetch = None`
- `from onkorag.workflows.radiotherapy_care import RTCare`
- `from onkorag.workflows.chemotherapy import ChemoCare`
- `from onkorag.agent.mock import MockAgentLLM`
- `self.mock_mode = isinstance(llm, MockAgentLLM)`
- `self.rt_care = RTCare(pipeline.cfg, offline=isinstance(llm, MockAgentLLM))`
- `self.chemo_care = ChemoCare(pipeline.cfg, offline=isinstance(llm, MockAgentLLM))`
- `self.research_workflow = None`
- `research_cfg = getattr(pipeline.cfg, 'research', None)`
- Conditional branch: `research_cfg and research_cfg.enabled`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('research.enabled requires research.cohort_dataset')
```


#### Collaborators and side effects

`AgentBudget`, `ChemoCare`, `RTCare`, `ScientificMethodWorkflow`, `ValueError`, `getattr`, `isinstance`, `load_cohort_records`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_system`

```python
def _system(self, prompt: str) -> str
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.extractive_only`.
- `return prompt`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
prompt
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_matches_patient_evidence`

```python
def _matches_patient_evidence(source: Evidence, case: dict) -> bool
```

Decorators: `staticmethod`.

Reject known tumor/population conflicts; allow explicitly generic sources.

#### Implementation behavior

- `entity = case.get('entity') or (case.get('icd10') or 'UNK')[:3]`
- Conditional branch: `source.entity not in ('*', entity)`.
- `normalize = lambda x: re.sub('[^a-z0-9]+', '', str(x).casefold().replace('stage', ''))`
- `histology = normalize(case.get('morphology') or '')`
- Conditional branch: `source.histology and histology and (not any((histology in normalize(x) or normalize(x) in histology for x in source.histology)))`.
- `stage = normalize(case.get('uicc') or '')`
- Conditional branch: `source.stages and stage and (not any((stage == normalize(x) for x in source.stages)))`.
- `patient_markers = [f'{k} {v}' for k, v in case.get('biomarkers', {}).items()]`
- `patient_markers += list(case.get('biomarkers', {}).keys()) + list(case.get('biomarkers', {}).values())`
- `patient_markers += list(case.get('variants', []))`
- `markers = [normalize(x) for x in patient_markers if x]`
- `known = [normalize(x) for x in source.biomarkers if x]`
- Conditional branch: `known and markers and (not any((any((x in y or y in x for y in markers)) for x in known)))`.
- `return True`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
False
True
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`any`, `case.get`, `case.get('biomarkers', {}).items`, `case.get('biomarkers', {}).keys`, `case.get('biomarkers', {}).values`, `list`, `normalize`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_retrieve_therapy_evidence`

```python
def _retrieve_therapy_evidence(self, case, labels: list[str], run: _Run) -> None
```

Decorators: none.

Run a non-LLM therapy evidence pathway even when compact prompts are enabled.

#### Implementation behavior

- Conditional branch: `'guideline_search' not in self.tools.tools`.
- `from datetime import date`
- `entity = case.entity`
- `histology = case.icdo3_morphology`
- `stage = case.uicc_stage`
- `marker_terms = [f'{key} {value}' for key, value in case.biomarkers.items()]`
- `marker_terms += [f"{v.gene} {v.hgvs_p or v.hgvs_c or ''}".strip() for v in case.variants]`
- `marker_terms += list(case.patho_findings.keys())`
- `marker_terms = list(dict.fromkeys((x for x in marker_terms if x)))[:8]`
- `context = ' '.join((x for x in (entity, histology, f'stage {stage}' if stage else '') if x))`
- `queries = [('baseline_guideline', f'{context} standard of care treatment sequence indication contraindications', 'guideline,evidence_summary')]`
- `queries.append(('baseline_clinical_study', f'{context} clinical study treatment efficacy eligibility', 'clinical_study'))`
- Conditional branch: `marker_terms`.
- Conditional branch: `case.prior_therapies`.
- `therapy_codes = sorted({code for label in labels for code in label.split('+')})`
- Iteration: `code` over `therapy_codes`.
- `queries.append(('label_dose', f'{context} tumor specific drug label indication dose dosage schedule', 'drug_label'))`
- `filters = {'entity': entity, 'histology': histology, 'stage': stage, 'biomarker': ','.join(marker_terms), 'not_after': date.today().isoformat()}`
- Iteration: `(kind, query, source_types)` over `queries`.
- Conditional branch: `not run.initial_evidence`.
- Conditional branch: `not self.mock_mode and self.b.max_evidence_extractions > 0`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`' '.join`, `','.join`, `THERAPY_DE.get`, `args.update`, `case.biomarkers.items`, `case.patho_findings.keys`, `date.today`, `date.today().isoformat`, `dict.fromkeys`, `extract_evidence_metadata`, `f"{v.gene} {v.hgvs_p or v.hgvs_c or ''}".strip`, `filters.items`, `label.split`, `len`, `list`, `queries.append`, `replace`, `run.initial_evidence.update`, `run.initial_evidence.values`, `run.open_questions.append`, `run.tool_log.append`, `self._matches_patient_evidence`, `self.tools.call`, `sorted`, `tuple`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_draft_careplan_fields`

```python
def _draft_careplan_fields(self, case: dict, evidence: dict[str, Evidence], run: _Run, allowed_therapies: list[str], research_studies: dict | None=None) -> dict[str, dict]
```

Decorators: none.

Ask for CarePlan fields in parent-first stages; the model never writes a FHIR resource.

#### Implementation behavior

- `results: dict[str, dict] = {}`
- `evidence_payload = [{'id': e.id, 'source': e.source, 'source_type': e.source_type, 'source_date': e.source_date, 'population_match': e.population_match, 'text': e.text, 'therapy_codes': list(e.therapy_codes), 'treatment_line': e.treatment_line, 'required_criteria': list(e.required_criteria), 'exclusionary_criteria': list(e.exclusionary_criteria), 'regimen': e.regimen} for e in evidence.values()]`
- Iteration: `(level_no, level)` over `enumerate(field_levels())`.
- Iteration: `path` over `FIELD_PATHS`.
- `return results`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
results
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(research_studies or {}).get`, `_normalized`, `checked.append`, `checked_nested`, `enumerate`, `evidence.values`, `field_levels`, `isinstance`, `item.get`, `json.dumps`, `list`, `proposal.get`, `raw.get`, `results.setdefault`, `run.tool_log.append`, `self._system`, `self.llm.complete_json`, `set`, `validate_field_results`, `validated.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_solve`

```python
def _solve(self, task: Task, depth: int, parent: int | None, run: _Run) -> Node
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `len(run.nodes) >= self.b.max_nodes`.
- `node = Node(len(run.nodes), task.prompt, depth, task.role, parent)`
- `node.evidence.update(run.initial_evidence)`
- `run.nodes.append(node)`
- `run.asked.add(task.key)`
- `findings: list[dict] = []`
- Iteration: `step` over `range(self.b.max_steps_per_node)`.
- `node.status = 'done'`
- `return node`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
node
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`','.join`, `Node`, `Task`, `c.get`, `date.today`, `date.today().isoformat`, `dict`, `json.dumps`, `len`, `list`, `map`, `node.children.append`, `node.claims.append`, `node.evidence.update`, `node.evidence.values`, `parse_node_action`, `range`, `run.asked.add`, `run.case_json.get`, `run.case_json.get('biomarkers', {}).values`, `run.nodes.append`, `run.open_questions.append`, `run.tool_log.append`, `self._solve`, `self._system`, `self.llm.complete_json`, `self.tools.call`, `self.tools.specs`, `sorted`, `tool_args.setdefault`, `x.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `draft`

```python
def draft(self, bundle: dict) -> Draft
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `bundle = strip_labels(bundle)`
- `case = parse_bundle(bundle, self.pseudo(patient_id(bundle)))`
- `labels, probs, cond = self.pipe.predict_set(case)`
- `k = self.pipe.cfg.conformal.max_set_size`
- `status, reason = ('draft', None)`
- Conditional branch: `not labels`.
- `run = _Run(case_summary(case))`
- `patient_first = self.research_workflow is not None`
- `citation_stage = None`
- Conditional branch: `status == 'draft' and patient_first`.
- Conditional branch: `status == 'draft' and (not patient_first) and (self.prefetch is not None)`.
- Conditional branch: `status == 'draft' and (not patient_first)`.
- `seeds, unhandled = seeds_for(bundle, case, self.b.max_seed_priority)`
- `research_policy_guidance = {}`
- Conditional branch: `status == 'draft' and self.research_workflow is not None`.
- Conditional branch: `status == 'draft' and (not patient_first)`.
- `research_studies = {}`
- Conditional branch: `status == 'draft' and self.research_workflow is not None`.
- `evidence = {e.id: e for n in run.nodes for e in n.evidence.values()}`
- `evidence.update(run.initial_evidence)`
- `field_results = self._draft_careplan_fields(run.case_json, evidence, run, labels, research_studies) if status == 'draft' else {path: {'value': None, 'citations': [], 'rationale': '', 'missing_reason': 'Plan deferred before field completion: ' + str(reason)} for path in FIELD_PATHS}`
- Conditional branch: `status == 'draft' and citation_stage is not None`.
- `options, dropped = ([], [])`
- `activity = field_results.get('CarePlan.activity', {}).get('value')`
- `proposals = activity if isinstance(activity, list) else []`
- `by_therapy = {p.get('therapy'): p for p in proposals if isinstance(p, dict)}`
- Iteration: `(rank, lab)` over `enumerate(labels, 1)`.
- `return Draft(case.pseudonym, case.entity, labels, probs, cond, status, reason, options, dropped, run, unhandled, self.pipe.research_hypotheses(case), field_results, research_studies)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
Draft(case.pseudonym, case.entity, labels, probs, cond, status, reason, options, dropped, run, unhandled, self.pipe.research_hypotheses(case), field_results, research_studies)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`' '.join`, `Draft`, `Evidence`, `Node`, `OutcomePolicyTrainer`, `_Run`, `_normalized`, `bool`, `by_therapy.get`, `case_summary`, `citation.get`, `citation_stage.attach_public_citations`, `citation_stage.patient_context`, `claims.append`, `enumerate`, `evidence.get`, `evidence.update`, `field_results.get`, `field_results.get('CarePlan.activity', {}).get`, `isinstance`, `len`, `list`, `n.evidence.values`, `node.evidence.update`, `node.evidence.values`, `options.append`, `p.get`, `parse_bundle`, `patient_id`, `proposal.get`, `rationale.strip`, `replace`, `research_evidence_map.update`, `research_evidence_map.values`, `research_policy_guidance.get`, `research_policy_guidance.get('task_guidance', {}).get`, `research_studies.get`, `research_studies.get('study_api', {}).get`, `run.candidates.append`, `run.nodes.append`, `run.open_questions.append`, `run.tool_log.append`, `seeds_for`, `self._draft_careplan_fields`, `self._matches_patient_evidence`, `self._retrieve_therapy_evidence`, `self._solve`, `self.pipe.gen.scorer.assess`, `self.pipe.predict_set`, `self.pipe.research_hypotheses`, `self.prefetch`, `self.pseudo`, `self.research_workflow.prepare_rag_guidance`, `self.research_workflow.run`, `self.tools.call`, `str`, `strip_labels`, `to_exploratory_evidence`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `calibration_example`

```python
def calibration_example(self, bundle: dict, is_supported) -> tuple[np.ndarray, np.ndarray] | None
```

Decorators: none.

(scores, supported) of all synthesis claims, for ConformalClaimFilter.calibrate.
`is_supported(text, citations) -> bool` is the annotator (a clinician in real use).

#### Implementation behavior

- `d = self.draft(bundle)`
- `cl = [c for o in d.options for c in o['claims']]`
- Conditional branch: `d.status != 'draft' or not cl`.
- `return (np.array([c['score'] for c in cl]), np.array([bool(is_supported(c['text'], c['citations'])) for c in cl]))`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
(np.array([c['score'] for c in cl]), np.array([bool(is_supported(c['text'], c['citations'])) for c in cl]))
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`bool`, `is_supported`, `np.array`, `self.draft`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, bundle: dict) -> TreatmentPlan
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `d = self.draft(bundle)`
- `cfg, flt = (self.pipe.cfg.conformal, self.pipe.claim_filter)`
- `evidence = {e.id: e for node in d.run.nodes for e in node.evidence.values()}`
- `opts, n_drop = ([], 0)`
- Iteration: `(i, o)` over `enumerate(d.options, 1)`.
- `a_t, a_c = (cfg.alpha_treatment, cfg.alpha_claims)`
- `guarantee = f"P(board label in options) >= {1 - a_t:.2f} ({('per entity' if d.group_conditional else 'marginal')}); P(all retained claims supported) >= {1 - a_c:.2f}; jointly >= {1 - a_t - a_c:.2f} (union bound). Valid only if calibration cases are exchangeable with this case and the agent is unchanged since claim calibration."`
- Conditional branch: `self.extractive_only or not flt.n_calibration`.
- `plan = TreatmentPlan(pseudonym=d.case_pseudonym, entity=d.entity, status=d.status, defer_reason=d.defer_reason, options=opts, alpha_treatment=a_t, alpha_claims=a_c, group_conditional=d.group_conditional, claim_scorer=self.pipe.gen.scorer.identity, claim_threshold=float(flt.tau), guarantee=guarantee, conformal_set=d.labels, dropped_options=d.dropped, claims_dropped=n_drop, open_questions=d.run.open_questions, research_hypotheses=d.research, unhandled_profiles=d.unhandled, prompt_tree=[{'id': n.id, 'parent': n.parent, 'depth': n.depth, 'role': n.role, 'prompt': n.prompt, 'n_evidence': len(n.evidence), 'n_claims': len(n.claims), 'status': n.status} for n in d.run.nodes], tool_calls=d.run.tool_log, evidence={key: {'source': e.source, 'source_type': e.source_type, 'source_date': e.source_date, 'population_match': e.population_match, 'evidence_level': e.evidence_level, 'entity': e.entity, 'therapy_codes': list(e.therapy_codes), 'histology': list(e.histology), 'stages': list(e.stages), 'biomarkers': list(e.biomarkers), 'retrieval_score': e.retrieval_score, 'text': e.text, 'evidence_quality': e.evidence_quality, 'treatment_line': e.treatment_line, 'required_criteria': list(e.required_criteria), 'exclusionary_criteria': list(e.exclusionary_criteria), 'regimen': e.regimen} for key, e in evidence.items()}, claim_candidates=d.run.candidates, field_results=d.field_results, research_studies=d.research_studies, claim_mode='extractive_uncalibrated' if self.extractive_only else 'conformal' if flt.n_calibration else 'uncalibrated_abstain')`
- `plan.radiotherapy = self.rt_care.apply(plan, patient_id(bundle))`
- `plan.chemotherapy = self.chemo_care.apply(plan, patient_id(bundle))`
- Conditional branch: `self.audit`.
- `return plan`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
plan
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(~keep).sum`, `KeptClaim`, `PlanOption`, `TreatmentPlan`, `all`, `bool`, `c.get`, `c['text'].strip`, `d.probs.get`, `enumerate`, `evidence.items`, `evidence[cid].text.strip`, `float`, `flt.keep`, `int`, `len`, `list`, `node.evidence.values`, `np.array`, `opts.append`, `patient_id`, `plan.to_dict`, `re.split`, `round`, `self.audit.write`, `self.chemo_care.apply`, `self.draft`, `self.rt_care.apply`, `zip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RecursiveAgent"]
  C --> M0["__init__"]
  C --> M1["_system"]
  C --> M2["_matches_patient_evidence"]
  C --> M3["_retrieve_therapy_evidence"]
  M3 --> M2
  C --> M4["_draft_careplan_fields"]
  M4 --> M1
  C --> M5["_solve"]
  M5 --> M5
  M5 --> M1
  C --> M6["draft"]
  M6 --> M4
  M6 --> M2
  M6 --> M3
  M6 --> M5
  C --> M7["calibration_example"]
  M7 --> M6
  C --> M8["run"]
  M8 --> M6
```
