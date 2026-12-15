# onkorag\research\adaptive_investigation.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\research\adaptive_investigation.py](C:/Users/radur/Desktop/onkorag/src/onkorag/research/adaptive_investigation.py)
Source SHA-256: `01d37ce05d5b18730fdd3daea261298354dfbe949940af025de8817f972d6c66`

## Module documentation

Bounded adaptive decision investigations with provenance and independent policy weights.

## InvestigationPolicy

Defined at [onkorag\research\adaptive_investigation.py:41](C:/Users/radur/Desktop/onkorag/src/onkorag/research/adaptive_investigation.py:41).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.baseline`, `self.rng`, `self.weights`.

### Method `__init__`

```python
def __init__(self, seed=20261025)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.weights = {}`
- `self.baseline = 0.0`
- `self.rng = np.random.default_rng(seed)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.random.default_rng`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `choose`

```python
def choose(self, embedding, state, available, training)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `vector = np.asarray(embedding, dtype=float)`
- `x = np.r_[1.0, vector, len(state['trace']) / 8, len(state['evidence']) / 23, len(state.get('unknowns', [])) / 10, float(bool(state['hypotheses'])), float(bool(state['studies']))]`
- `w = np.asarray(self.weights.setdefault(str(len(x)), np.zeros((len(x), len(ACTIONS))).tolist()))`
- `logits = np.clip(x @ w, -20, 20)`
- `logits[[a not in available for a in ACTIONS]] = -np.inf`
- `probs = np.exp(logits - logits.max())`
- `probs /= probs.sum()`
- `index = int(self.rng.choice(len(ACTIONS), p=probs)) if training else int(probs.argmax())`
- `return {'action': ACTIONS[index], 'features': x.tolist(), 'probabilities': probs.tolist(), 'training': training}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'action': ACTIONS[index], 'features': x.tolist(), 'probabilities': probs.tolist(), 'training': training}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`bool`, `float`, `int`, `len`, `logits.max`, `np.asarray`, `np.clip`, `np.exp`, `np.zeros`, `np.zeros((len(x), len(ACTIONS))).tolist`, `probs.argmax`, `probs.sum`, `probs.tolist`, `self.rng.choice`, `self.weights.setdefault`, `state.get`, `str`, `x.tolist`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `update`

```python
def update(self, traces, reward)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `learnable = [t for t in traces if t['training'] and sum((p > 0 for p in t['probabilities'])) > 1 and (not t.get('technical_failure'))]`
- Iteration: `t` over `learnable`.
- `credits = [t.get('step_reward', reward) for t in learnable]`
- Conditional branch: `credits`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`ACTIONS.index`, `len`, `max`, `np.array`, `np.outer`, `np.zeros`, `np.zeros((len(x), len(ACTIONS))).tolist`, `self.weights.setdefault`, `str`, `sum`, `t.get`, `w.tolist`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `state`

```python
def state(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return {'schema': 'adaptive-investigation/v1', 'weights': self.weights, 'baseline': self.baseline, 'rng': self.rng.bit_generator.state}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'schema': 'adaptive-investigation/v1', 'weights': self.weights, 'baseline': self.baseline, 'rng': self.rng.bit_generator.state}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `restore`

```python
def restore(self, s)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `s.get('schema') != 'adaptive-investigation/v1'`.
- `self.weights = s['weights']`
- `self.baseline = s['baseline']`
- `self.rng.bit_generator.state = s['rng']`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Wrong investigation policy schema')
```


#### Collaborators and side effects

`ValueError`, `s.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["InvestigationPolicy"]
  C --> M0["__init__"]
  C --> M1["choose"]
  C --> M2["update"]
  C --> M3["state"]
  C --> M4["restore"]
```

## AdaptiveTrainer

Defined at [onkorag\research\adaptive_investigation.py:227](C:/Users/radur/Desktop/onkorag/src/onkorag/research/adaptive_investigation.py:227).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `OutcomePolicyTrainer`.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
narrative_last = True
```


Instance attributes assigned directly in this class: `self._field_context`, `self._source_context`, `self.investigation_policy`.

### Method `__init__`

```python
def __init__(self, *args, **kwargs)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `super().__init__(*args, **kwargs)`
- `self.investigation_policy = InvestigationPolicy()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`InvestigationPolicy`, `super`, `super().__init__`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `emit_event`

```python
def emit_event(self, kind, **payload)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `observer = getattr(self, 'event_observer', None)`
- Conditional branch: `callable(observer)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`callable`, `getattr`, `observer`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `investigate`

```python
def investigate(self, case, bundle, index_id, training)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `adapter = getattr(self.workflow.study_agent, 'cohort_adapter', None)`
- `embedding, key = self.embedding_cache.get(bundle, adapter)`
- `facts = patient_facts(case)`
- Conditional branch: `getattr(self.workflow, 'benchmark_registry', {}).get('receptor_normalization')`.
- `from .field_policy import explicit_treatment_line`
- `facts['treatment_line'] = explicit_treatment_line(bundle, case)`
- Conditional branch: `getattr(self.workflow, 'benchmark_registry', {}).get('version') == 'regimen-treatment-demo-v2'`.
- `state = {'patient_facts': facts, 'decision': 'therapy.recommendation', 'trace': [], 'evidence': [], 'hypotheses': [], 'studies': [], 'unknowns': [], 'seen_questions': [], 'embedding_key': key}`
- `state['unknowns'] = [k for k in ['treatment_line', 'prior_therapies', 'age_at_dx'] if not facts.get(k)]`
- `state['candidate_eligibility_gaps'] = []`
- `done = set()`
- `traces = []`
- `failures = {}`
- Iteration: `step` over `range(12)`.
- Conditional branch: `not state['studies']`.
- Conditional branch: `not state['studies'] and state['study_status'].get('status') == 'candidate'`.
- `self.emit_event('investigation_finished', study_status=state['study_status'], stop_reason=state.get('stop_reason'))`
- `return (state, traces)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(state, traces)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`'; '.join`, `_select`, `_study_rows`, `all`, `answer.strip`, `answer.strip().endswith`, `any`, `assess`, `audit_missingness`, `available.add`, `bool`, `callable`, `checked.get`, `context_from_bundle`, `done.add`, `execute`, `execute_outcome_audits`, `expected_interpretation`, `explicit_treatment_line`, `facts.get`, `failures.get`, `feasible_designs`, `formulate`, `getattr`, `getattr(self.workflow, 'benchmark_registry', {}).get`, `group_for`, `hasattr`, `interpretation`, `interpretations.append`, `json.dumps`, `len`, `missing_known_facts`, `normalized_facts`, `normalized_question`, `patient_facts`, `r.get`, `r.get('simulation', {}).get`, `r.get('study_observations', {}).get`, `range`, `registry.get`, `result.get`, `s.get`, `s.get('sqlite_execution', {}).get`, `self.embedding_cache.get`, `self.emit_event`, `self.investigation_policy.choose`, `self.llm.complete_text`, `self.llm.complete_text('Which conclusion follows from this executed study? Return exactly one option. An interval crossing zero is inconclusive, not equivalence. Equivalence requires its prespecified test to pass. A separate exploratory preference is not a statistical conclusion; do not call it significant. No clinical efficacy claim.', '### TASK\n' + json.dumps({'field': state['decision'], 'request_stage': 'investigation', 'question': question, 'state': facts, 'studies': [study], 'options': ['supports_association', 'contradicts_association', 'inconclusive', 'equivalent_within_margin']})).strip`, `self.patient_context`, `self.study_observer`, `self.workflow.study_agent.run`, `set`, `state.get`, `state['candidate_eligibility_gaps'].append`, `state['seen_questions'].append`, `state['studies'].extend`, `state['study_status'].get`, `state['trace'].append`, `state['unknowns'].append`, `study.get`, `study.get('sqlite_execution', {}).get`, `sum`, `t.get`, `tool_question`, `traces.append`, `valid_question`, `validate_candidates`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `episode`

```python
def episode(self, *, case, bundle, reference_plan, training, index_id, loss_mask=(), previous_fields=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `getattr(self.workflow, 'benchmark_registry', {}).get('receptor_normalization')`.
- `state, traces = self.investigate(case, bundle, index_id, training)`
- `self._field_context = None`
- `draft_args = (case, bundle, state['evidence'], state['studies'], {'investigation': state['trace']})`
- `from .exploratory_decision import can_draft`
- `draftable = any((can_draft(s) for s in state['studies']))`
- Conditional branch: `not draftable`.
- `from .candidate_evidence import study_sources, validate_candidates, available_recorded_fields`
- `self._source_context = state['evidence'] + study_sources(state['studies'])`
- `draft, sources, queries = self.attach_public_citations(draft, case)`
- Conditional branch: `hasattr(self.evaluator, 'nli')`.
- `from .medication_candidates import reconcile_fields`
- `draft = reconcile_fields(draft)`
- `reference = {n.path: field_value(reference_plan, bundle, n.path) for level in field_levels() for n in level if n.path.startswith('therapy.')}`
- `target_issues = target_consistency_issues(reference_plan)`
- `similarity_exclusions = set(loss_mask) | ({'therapy.recommendation', 'therapy.regimen', 'therapy.rationale'} if target_issues else set())`
- `from onkorag.training.target_contract import audit_targets`
- `scored, annotation_audit = audit_targets(reference, reference_plan, bundle)`
- `scored = {k: v for k, v in scored.items() if k not in similarity_exclusions}`
- `clinical = {k: v for k, v in draft.items() if k.startswith('therapy.') and k not in loss_mask}`
- `acceptance = self.evaluator.evaluate(clinical, {}, sources, bundle=bundle)`
- `metrics = self.evaluator.evaluate(clinical, scored, sources, bundle=bundle)`
- `result = deepcopy(draft)`
- `technical = []`
- `accepted = 0`
- `rejected = 0`
- Iteration: `(path, row)` over `result.items()`.
- `from .exploratory_decision import attach_evidence_field`
- `result = attach_evidence_field(result, state['studies'])`
- `from .conclusive_gate import gate_fields`
- `from .study_treatment import preferred_arm`
- `preferred, _ = preferred_arm(state['studies'])`
- Conditional branch: `preferred is not None`.
- Conditional branch: `getattr(self.workflow, 'benchmark_registry', {}).get('version') == 'regimen-treatment-demo-v2'`.
- `result, study_gate = gate_fields(result, state['studies'], sources=sources, facts=state.get('patient_facts', patient_facts(case)))`
- `accepted = sum((path.startswith('therapy.') and present(row.get('value')) and (row.get('verification') == 'accepted_evidence') for path, row in result.items()))`
- `metrics = self.evaluator.evaluate({k: v for k, v in result.items() if k.startswith('therapy.') and k not in loss_mask}, scored, sources, bundle=bundle)`
- Iteration: `path` over `list(result)`.
- `from onkorag.agent.recommendation_assembly import assemble_recommendation`
- `from .clinical_contracts import candidate_selection`
- `medication = result.get('therapy.medication', {})`
- `selected = candidate_selection(medication.get('medication_candidates', []), state.get('patient_facts', patient_facts(case)), sources)`
- `medication['medication_candidates'] = selected`
- `medication['selection_status'] = 'candidates_only' if not any((c['selection']['status'] == 'eligible_for_review' for c in selected)) else 'eligible_options_require_review'`
- `result = final_narrative(assemble_recommendation(reconcile_fields(result), bundle))`
- `rejected += sum((r.get('verification') == 'rejected_unsupported' and (not present(r.get('value'))) for r in draft.values()))`
- `repeat = sum((t['status'] in {'rejected_question', 'fact_conflict'} for t in state['trace']))`
- `feasibility_credit = 0.25 if any((t['action'] == 'check_feasibility' and t['status'] == 'answered' for t in state['trace'])) and (not state.get('feasible')) else 0`
- `opportunities = available_recorded_fields(state['evidence']) - set(study_gate['blocked_fields'])`
- `avoidable = sum((not present(result.get(path, {}).get('value')) for path in opportunities))`
- `reward = float(np.clip((accepted - 0.25 * avoidable + 0.5 * metrics['quality'] - rejected - 0.5 * sum((r.get('generation_issue') == 'patient_fact_conflict' for r in result.values())) - 0.5 * repeat + feasibility_credit - 0.01 * len(traces)) / max(1, len(clinical)), -1, 1))`
- Conditional branch: `getattr(self.workflow, 'benchmark_registry', {}).get('version') == 'regimen-treatment-demo-v2'`.
- `seen_findings = set()`
- Iteration: `t` over `traces`.
- Conditional branch: `training`.
- `empty = {'quality': 0.0, 'unsupported': 0.0, 'contradiction': 0.0, 'fields': {}}`
- `from .decision_objects import decisions_from_fields`
- `from .modality_alignment import modality_index`
- `decisions = result.get('_decision_objects', {}).get('value', decisions_from_fields(result))`
- `attempt_failures = list(technical)`
- `recovered = [p for p in technical if result.get(p, {}).get('verification') == 'accepted_evidence' and present(result[p].get('value'))]`
- `technical = [p for p in technical if p not in recovered]`
- `return {'attempt_failure_fields': attempt_failures, 'recovered_fields': recovered, 'decision_objects': decisions, 'modality_index': modality_index(bundle), 'generated_fields': result, 'baseline_fields': {}, 'reference_fields': reference, 'before': empty, 'after': metrics, 'reward': reward, 'metrics': metrics, 'investigation': state, 'investigation_policy_trace': traces, 'policy_update_skipped': not training, 'technical_failure_fields': technical, 'field_action_updates': [], 'research': {'studies': state['studies']}, 'public_evidence': sources, 'public_citation_queries': queries, 'training': training, 'loss_mask': list(loss_mask), 'update': {'scope': 'adaptive question/action policy', 'accepted': accepted, 'rejected': rejected, 'recorded_information_opportunities': sorted(opportunities), 'unfilled_opportunities': avoidable}, 'target_audit': {'annotations': annotation_audit, 'issues': target_issues, 'similarity_exclusions': sorted(similarity_exclusions)}, 'output_validation': {'study_gate': study_gate, 'accepted_fields': accepted, 'rejected_fields': rejected, 'narrative_source': 'accepted_structured_fields_only'}}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
clarification_episode(self, case, bundle, report, training, index_id, loss_mask)
{'attempt_failure_fields': attempt_failures, 'recovered_fields': recovered, 'decision_objects': decisions, 'modality_index': modality_index(bundle), 'generated_fields': result, 'baseline_fields': {}, 'reference_fields': reference, 'before': empty, 'after': metrics, 'reward': reward, 'metrics': metrics, 'investigation': state, 'investigation_policy_trace': traces, 'policy_update_skipped': not training, 'technical_failure_fields': technical, 'field_action_updates': [], 'research': {'studies': state['studies']}, 'public_evidence': sources, 'public_citation_queries': queries, 'training': training, 'loss_mask': list(loss_mask), 'update': {'scope': 'adaptive question/action policy', 'accepted': accepted, 'rejected': rejected, 'recorded_information_opportunities': sorted(opportunities), 'unfilled_opportunities': avoidable}, 'target_audit': {'annotations': annotation_audit, 'issues': target_issues, 'similarity_exclusions': sorted(similarity_exclusions)}, 'output_validation': {'study_gate': study_gate, 'accepted_fields': accepted, 'rejected_fields': rejected, 'narrative_source': 'accepted_structured_fields_only'}}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`acceptance['fields'].get`, `administrative_fields`, `all`, `any`, `assemble_recommendation`, `assess`, `attach_evidence_field`, `audit_targets`, `available_recorded_fields`, `callable`, `can_draft`, `candidate_selection`, `clarification_episode`, `compatible_ids`, `context_from_bundle`, `decisions_from_fields`, `deepcopy`, `design_credit`, `draft.items`, `draft.values`, `e.get`, `field_levels`, `field_value`, `final_narrative`, `float`, `gate_fields`, `getattr`, `getattr(self.workflow, 'benchmark_registry', {}).get`, `group_for`, `hasattr`, `json.dumps`, `k.startswith`, `len`, `list`, `max`, `medication.get`, `min`, `modality_index`, `n.path.startswith`, `new.append`, `node.path.startswith`, `norm`, `normalized_reward`, `np.clip`, `path.startswith`, `patient_facts`, `preferred_arm`, `present`, `r.get`, `reconcile_fields`, `report['gaps'].append`, `result.get`, `result.get('_decision_objects', {}).get`, `result.get('_regimen_options', {}).get`, `result.get(p, {}).get`, `result.get(path, {}).get`, `result.items`, `result.values`, `result[p].get`, `row.get`, `row.pop`, `s.get`, `score.get`, `scored.items`, `seen_findings.add`, `self.attach_public_citations`, `self.draft_fields`, `self.evaluator.evaluate`, `self.investigate`, `self.investigation_policy.update`, `self.retrieve`, `set`, `sorted`, `state.get`, `state['patient_facts'].get`, `str`, `study_sources`, `sum`, `t.get`, `target_consistency_issues`, `technical.append`, `validate_candidates`, `{s['id']: s for s in sources + matched}.values`, `{s['id']: s for s in sources + protocols}.values`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["AdaptiveTrainer"]
  C --> M0["__init__"]
  C --> M1["emit_event"]
  C --> M2["investigate"]
  M2 --> M1
  C --> M3["episode"]
  M3 --> M2
```
