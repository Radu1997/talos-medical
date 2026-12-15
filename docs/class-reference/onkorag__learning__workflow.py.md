# onkorag\learning\workflow.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\learning\workflow.py](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/workflow.py)
Source SHA-256: `47a0690716454d828a6b7c93fb94ccb70654ad04754fdc8807b4a5cbfe6000fb`

## Module documentation

Paired FHIR/CarePlan environment training with frozen, donor-disjoint calibration.

## CarePlanWorkflow

Defined at [onkorag\learning\workflow.py:115](C:/Users/radur/Desktop/onkorag/src/onkorag/learning/workflow.py:115).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 7. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.agent`, `self.artifact`, `self.cases`, `self.env`, `self.feat`, `self.protocol`, `self.retriever`.

### Method `__init__`

```python
def __init__(self, cfg, pairs, chunks, audit_path, *, mock=False, llm=None, retrieval_embedder=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `any((r.get('synthetic_test_only') for r in pairs)) and (not mock)`.
- Conditional branch: `not chunks or len({c.id for c in chunks}) != len(chunks)`.
- `self.cfg, self.pairs, self.mock = (cfg, pairs, mock)`
- `pseudo = Pseudonymizer(b'onkorag-paired-workflow-offline-fixtures') if mock else Pseudonymizer.from_env(cfg.privacy.pseudonym_key_env)`
- `egress = EgressPolicy(cfg.privacy.egress_allowlist)`
- `encoders = [] if mock else build_patient_encoders(cfg, egress, case_key=pseudo)`
- `text_encoder = None`
- Conditional branch: `not mock and cfg.huggingface.enabled`.
- `self.cases = {}`
- Iteration: `row` over `pairs`.
- `train = [r for r in pairs if r['split'] == 'train']`
- `self.feat = Featurizer(encoders).fit([self.cases[r['id']] for r in train])`
- `X = self.feat.transform([self.cases[r['id']] for r in train])`
- `self.env = AgentEnvironment(X, [r['label'] for r in train])`
- Conditional branch: `any((r['label'] not in self.env.classes_ for r in pairs))`.
- Conditional branch: `retrieval_embedder is None and text_encoder is not None`.
- `retriever = HybridRetriever(chunks, embed=retrieval_embedder)`
- `audit_path = Path(audit_path)`
- `audit_path.parent.mkdir(parents=True, exist_ok=True)`
- `pipe = OncoPipeline(cfg, self.feat, RationaleGenerator(retriever, MockLLM(), scorer=MockSupportScorer() if mock else NLIScorer(cfg.claim_scorer)), [], AuditLog(audit_path))`
- `pipe.clf = self.env`
- Conditional branch: `llm is None`.
- `public_guidance = GuidelineSearch.from_jsonl(retriever, cfg.research.public_evidence_file)`
- `self.agent = RecursiveAgent(pipe, ToolRegistry([public_guidance]), llm, pseudo, AgentBudget(compact_prompts=True), extractive_only=False)`
- `self.agent.prefetch = EnvironmentRetriever(chunks, self.env, embed=retrieval_embedder)`
- `self.retriever = retriever`
- `self.agent.rt_care.offline = self.agent.chemo_care.offline = mock`
- `source = Path(__file__).parents[1]`
- `self.protocol = digest({'config': clean_config(asdict(cfg)), 'mock': mock, 'pairs': [{k: r[k] for k in ('id', 'split', 'donor_hash', 'input_sha256', 'label', 'reference_kind', 'synthetic_test_only', 'dataset_kind')} | {'reference': digest(r['reference'])} for r in pairs], 'literature': [asdict(c) for c in chunks], 'training_vectors': X.tolist(), 'source': {str(p.relative_to(source)): digest(p.read_text(encoding='utf-8')) for p in sorted(source.rglob('*.py'))}})`
- `self.artifact = None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Synthetic reference plans are test fixtures: run with --mock, not as clinical ground truth')
raise ValueError('Separate literature corpus with unique evidence IDs is required')
raise ValueError('Held-out reference treatment outside the trained label space; coverage cannot be established')
raise ValueError('Configure [llm] credentials for live care-plan generation')
```


#### Collaborators and side effects

`AgentBudget`, `AgentEnvironment`, `AuditLog`, `EgressPolicy`, `EnvironmentRetriever`, `Featurizer`, `Featurizer(encoders).fit`, `GuidelineSearch.from_jsonl`, `HuggingFaceTextEncoder`, `HybridRetriever`, `MockAgentLLM`, `MockLLM`, `MockSupportScorer`, `NLIScorer`, `OncoPipeline`, `OpenAICompatibleLLM`, `Path`, `Pseudonymizer`, `Pseudonymizer.from_env`, `RationaleGenerator`, `RecursiveAgent`, `ToolRegistry`, `ValueError`, `X.tolist`, `any`, `asdict`, `audit_path.parent.mkdir`, `build_patient_encoders`, `cfg.llm.token`, `clean_config`, `digest`, `encoders.append`, `len`, `p.read_text`, `p.relative_to`, `parse_bundle`, `patient_input`, `pseudo`, `r.get`, `self.feat.transform`, `sorted`, `source.rglob`, `str`, `validate_patient_bundle`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `train`

```python
def train(self, metric, *, epochs=1, learning_rate=0.05, noise_std=0.01, max_episodes=100, retrieval_eval_queries=())
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.env.frozen or epochs < 1 or max_episodes < 1 or (not math.isfinite(noise_std)) or (noise_std < 0)`.
- Conditional branch: `not self.mock and metric.semantic.identity.get('backend') != 'bert-score'`.
- `pipe = self.agent.pipe`
- `original_predict = pipe.predict_set`
- `def training_prediction(case):     p = self.env.predict_proba(self.feat.transform([case]))[0]     return ([self.env.classes_[int(p.argmax())]], dict(zip(self.env.classes_, map(float, p))), False)`
- `pipe.predict_set = training_prediction`
- `self.env.noise_std = noise_std`
- `history = []`
- Protected execution with handlers for .
- `self.env.freeze()`
- `self._calibrate_treatment()`
- `retrieval_eval = retrieval_report(self.retriever, retrieval_eval_queries) if retrieval_eval_queries else {'evaluated_queries': 0, 'macro_average': {}, 'status': 'not_run_no_clinician_or_curator_labeled_relevant_evidence'}`
- `self.artifact = {'schema': 'careplan-environment/v1', 'protocol': self.protocol, 'weights': self.env.state(), 'history': history, 'mock': self.mock, 'retrieval': {'method': 'BM25+dense cosine (dense active only when an embedder is configured)', 'metadata_filters': ['entity', 'histology', 'stage', 'biomarker', 'publication_date'], 'evaluation': retrieval_eval}, 'training': {'epochs': epochs, 'learning_rate': learning_rate, 'noise_std': noise_std, 'similarity_threshold': metric.threshold, 'structural_floor': metric.floor, 'semantic_model': metric.semantic.identity}, 'weight_scope': 'latent-distance and literature ranking; hosted LLM parameters unchanged'}`
- `return self.artifact`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.artifact
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid training settings or frozen environment')
raise ValueError('Live training requires real BERTScore')
```


#### Collaborators and side effects

`' '.join`, `ValueError`, `all`, `bool`, `digest`, `history.append`, `len`, `math.isfinite`, `metric.compare`, `metric.semantic.identity.get`, `o['therapy'].split`, `patient_input`, `range`, `retrieval_report`, `self._calibrate_treatment`, `self.agent.draft`, `self.env.freeze`, `self.env.state`, `self.env.update`, `self.feat.transform`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `restore`

```python
def restore(self, artifact)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `artifact['protocol'] != self.protocol or artifact['mock'] != self.mock`.
- `self.env.restore(artifact['weights'])`
- `self.artifact = artifact`
- `self._calibrate_treatment()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Environment artifact does not match data, encoder, evidence, settings or code')
```


#### Collaborators and side effects

`ValueError`, `self._calibrate_treatment`, `self.env.restore`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_calibrate_treatment`

```python
def _calibrate_treatment(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `rows = [r for r in self.pairs if r['split'] == 'calibration']`
- `rows = list({r['donor_hash']: r for r in rows}.values())`
- `self.agent.pipe.calibrate([self.cases[r['id']] for r in rows])`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`list`, `self.agent.pipe.calibrate`, `{r['donor_hash']: r for r in rows}.values`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `predict`

```python
def predict(self, bundle, *, row=None, source_donor_id=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not self.artifact or not self.env.frozen`.
- `pid = validate_patient_bundle(bundle)`
- `fitted = [r for r in self.pairs if r['split'] in {'train', 'calibration', 'claim_calibration'}]`
- Conditional branch: `row is not None`.
- `plan = self.agent.run(patient_input(bundle))`
- `raw = plan.to_dict()`
- `raw['claim_threshold'] = plan.claim_threshold if math.isfinite(plan.claim_threshold) else None`
- `cp = plan.to_fhir()`
- `q, conditional = self.agent.pipe.cp.threshold(plan.entity if self.cfg.conformal.mondrian_by_entity else None)`
- `return {'environment_sha256': digest(self.artifact), 'protocol': self.protocol, 'dataset_kind': self.pairs[0]['dataset_kind'], 'input_sha256': digest(bundle), 'donor_hash': row['donor_hash'] if row else digest(source_donor_id or pid), 'split': row['split'] if row else 'inference', 'mock': self.mock, 'careplan_fhir': cp, 'careplan_text': careplan_to_text(cp), 'plan': raw, 'uncertainty': {'treatment': {'prediction_set': plan.conformal_set, 'target_coverage': 1 - self.cfg.conformal.alpha_treatment, 'n_calibration': self.agent.pipe.cp.n_calibration, 'group_conditional': conditional, 'threshold': q if math.isfinite(q) else None, 'reference_target': 'synthetic software-test target; not clinical ground truth' if any((r.get('synthetic_test_only') for r in self.pairs)) else 'recorded received treatment modalities; not a recommendation or treatment benefit' if self.pairs[0]['dataset_kind'] == 'received_treatment_proxy' else 'paired MTB recommendation, not optimal treatment', 'label_space': list(self.env.classes_), 'score': self.cfg.conformal.score, 'threshold_kind': 'finite' if math.isfinite(q) else 'positive_infinity', 'assumptions': 'Fixed model and exchangeable source donors; not a probability of treatment benefit.'}, 'hallucinations': hallucination_report(raw, self.agent.pipe.claim_filter)}, 'workflows': {'radiotherapy': plan.radiotherapy, 'chemotherapy': plan.chemotherapy}}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'environment_sha256': digest(self.artifact), 'protocol': self.protocol, 'dataset_kind': self.pairs[0]['dataset_kind'], 'input_sha256': digest(bundle), 'donor_hash': row['donor_hash'] if row else digest(source_donor_id or pid), 'split': row['split'] if row else 'inference', 'mock': self.mock, 'careplan_fhir': cp, 'careplan_text': careplan_to_text(cp), 'plan': raw, 'uncertainty': {'treatment': {'prediction_set': plan.conformal_set, 'target_coverage': 1 - self.cfg.conformal.alpha_treatment, 'n_calibration': self.agent.pipe.cp.n_calibration, 'group_conditional': conditional, 'threshold': q if math.isfinite(q) else None, 'reference_target': 'synthetic software-test target; not clinical ground truth' if any((r.get('synthetic_test_only') for r in self.pairs)) else 'recorded received treatment modalities; not a recommendation or treatment benefit' if self.pairs[0]['dataset_kind'] == 'received_treatment_proxy' else 'paired MTB recommendation, not optimal treatment', 'label_space': list(self.env.classes_), 'score': self.cfg.conformal.score, 'threshold_kind': 'finite' if math.isfinite(q) else 'positive_infinity', 'assumptions': 'Fixed model and exchangeable source donors; not a probability of treatment benefit.'}, 'hallucinations': hallucination_report(raw, self.agent.pipe.claim_filter)}, 'workflows': {'radiotherapy': plan.radiotherapy, 'chemotherapy': plan.chemotherapy}}
```


Explicitly raised exceptions:

```python
raise ValueError('Train/freeze or restore an environment before inference')
raise ValueError('Inference row/bundle must be in a held-out split')
raise ValueError('Inference patient overlaps a fitted/calibration donor')
```


#### Collaborators and side effects

`ValueError`, `any`, `careplan_to_text`, `digest`, `hallucination_report`, `list`, `math.isfinite`, `patient_input`, `plan.to_dict`, `plan.to_fhir`, `r.get`, `self.agent.pipe.cp.threshold`, `self.agent.run`, `validate_patient_bundle`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `calibrate_claims`

```python
def calibrate_claims(self, reviewed_results)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `grouped = {}`
- `expected = {r['input_sha256']: r['donor_hash'] for r in self.pairs if r['split'] == 'claim_calibration'}`
- `allowed = set(expected.values())`
- `seen = set()`
- Iteration: `(result, review)` over `reviewed_results`.
- Conditional branch: `set(grouped) != allowed or seen != set(expected)`.
- `examples = [(np.array([x for x, _ in values]), np.array([y for _, y in values], dtype=bool)) for values in grouped.values()]`
- `self.agent.pipe.calibrate_claims(examples)`
- `filt = self.agent.pipe.claim_filter`
- `return {'environment_sha256': digest(self.artifact), 'alpha': filt.alpha, 'n': filt.n_calibration, 'threshold': filt.tau if math.isfinite(filt.tau) else None, 'threshold_kind': 'finite' if math.isfinite(filt.tau) else 'positive_infinity' if filt.tau > 0 else 'negative_infinity', 'review_sha256': digest(reviewed_results)}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'environment_sha256': digest(self.artifact), 'alpha': filt.alpha, 'n': filt.n_calibration, 'threshold': filt.tau if math.isfinite(filt.tau) else None, 'threshold_kind': 'finite' if math.isfinite(filt.tau) else 'positive_infinity' if filt.tau > 0 else 'negative_infinity', 'review_sha256': digest(reviewed_results)}
```


Explicitly raised exceptions:

```python
raise ValueError('Claim calibration requires held-out results from this frozen environment')
raise ValueError('Claim calibration input does not match its manifest donor')
raise ValueError('Duplicate claim calibration result')
raise ValueError('Review every claim-calibration donor, including empty/deferred results')
```


#### Collaborators and side effects

`ValueError`, `digest`, `expected.get`, `expected.values`, `grouped.setdefault`, `grouped.setdefault(result['donor_hash'], []).extend`, `grouped.values`, `labels`, `math.isfinite`, `np.array`, `seen.add`, `self.agent.pipe.calibrate_claims`, `set`, `zip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `restore_claims`

```python
def restore_claims(self, calibration)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `calibration['environment_sha256'] != digest(self.artifact) or calibration['alpha'] != self.cfg.conformal.alpha_claims`.
- Conditional branch: `calibration['n'] < 1 or calibration['threshold_kind'] not in {'finite', 'positive_infinity', 'negative_infinity'}`.
- `filt = self.agent.pipe.claim_filter`
- `filt.tau = calibration['threshold'] if calibration['threshold_kind'] == 'finite' else math.inf if calibration['threshold_kind'] == 'positive_infinity' else -math.inf`
- Conditional branch: `calibration['threshold_kind'] == 'finite' and (type(filt.tau) not in (int, float) or not math.isfinite(filt.tau))`.
- `filt.n_calibration = calibration['n']`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Claim calibration invalid after environment/configuration changes')
raise ValueError('Invalid claim calibration artifact')
raise ValueError('Invalid claim threshold')
```


#### Collaborators and side effects

`ValueError`, `digest`, `math.isfinite`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CarePlanWorkflow"]
  C --> M0["__init__"]
  C --> M1["train"]
  M1 --> M3
  C --> M2["restore"]
  M2 --> M3
  C --> M3["_calibrate_treatment"]
  C --> M4["predict"]
  C --> M5["calibrate_claims"]
  C --> M6["restore_claims"]
```
