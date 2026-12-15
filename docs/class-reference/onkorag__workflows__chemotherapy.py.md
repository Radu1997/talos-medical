# onkorag\workflows\chemotherapy.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\workflows\chemotherapy.py](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/chemotherapy.py)
Source SHA-256: `29920f7f72f0e5a43b981d8493260870ce03c4672a239149ea5f5dec03d6c9dc`

## Module documentation

CH-triggered computational drug discovery; never synthesis or prescribing.

Dedicated services implement onkorag.chemo/v1, not a native HF/BioNeMo API.
Only validated omics and protocol fields leave the process, never the FHIR bundle.

## ResponseConformal

Defined at [onkorag\workflows\chemotherapy.py:91](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/chemotherapy.py:91).

### Class documentation

Max error across each donor's complete generated candidate set; assay coverage only.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.q`, `self.training`.

### Method `__init__`

```python
def __init__(self, path, pipeline_id, alpha, max_candidates)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not 0 < alpha < 1`.
- `data = json.loads(Path(path).read_text(encoding='utf-8'))`
- Conditional branch: `data.get('schema_version') != 'chemo-calibration/v1' or data.get('pipeline_id') != pipeline_id`.
- `self.alpha, self.donors = (alpha, set())`
- `training = data['training_donor_ids']`
- Conditional branch: `not isinstance(training, list) or any((not isinstance(x, str) or not x.strip() for x in training))`.
- `self.training = set(training)`
- `records, scores = (data['records'], [])`
- Conditional branch: `not isinstance(records, list) or not records`.
- Iteration: `row` over `records`.
- `self.q = conformal_quantile(np.array(scores), alpha)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid response alpha')
raise ValueError('Calibration pipeline mismatch')
raise ValueError('Declare training donors')
raise ValueError('Independent experimental references required')
raise ValueError('Calibration donors overlap')
raise ValueError('All generated candidates require independently reviewed assay references')
raise ValueError('Candidate reference mismatch')
```


#### Collaborators and side effects

`Path`, `Path(path).read_text`, `ValueError`, `abs`, `any`, `conformal_quantile`, `data.get`, `fraction`, `isinstance`, `json.loads`, `len`, `max`, `np.array`, `predictions.items`, `scores.append`, `self.donors.add`, `set`, `text`, `x.strip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `check_donor`

```python
def check_donor(self, donor)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `donor in self.donors or donor in self.training`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Inference donor overlaps calibration/training')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `intervals`

```python
def intervals(self, predictions, donor)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.check_donor(donor)`
- `finite = math.isfinite(self.q)`
- `return {'status': 'assay_calibrated' if finite else 'insufficient_calibration', 'method': 'donor_max_absolute_candidate_assay_error_split_conformal', 'alpha': self.alpha, 'target_simultaneous_coverage': 1 - self.alpha, 'n_calibration_donors': len(self.donors), 'radius': self.q if finite else None, 'units': 'viability_fraction', 'intervals': {k: [max(0.0, fraction(v) - self.q), min(1.0, fraction(v) + self.q)] for k, v in predictions.items()} if finite else None, 'clinical_efficacy_established': False, 'hallucination_free': False, 'assumptions': ['Exchangeable donors and complete candidate sets from the frozen discovery/response workflow.', 'Independent accurate assays using the same protocol; no tuning on calibration donors.', 'Marginal assay coverage does not establish safety, synthesis feasibility or patient benefit.']}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'assay_calibrated' if finite else 'insufficient_calibration', 'method': 'donor_max_absolute_candidate_assay_error_split_conformal', 'alpha': self.alpha, 'target_simultaneous_coverage': 1 - self.alpha, 'n_calibration_donors': len(self.donors), 'radius': self.q if finite else None, 'units': 'viability_fraction', 'intervals': {k: [max(0.0, fraction(v) - self.q), min(1.0, fraction(v) + self.q)] for k, v in predictions.items()} if finite else None, 'clinical_efficacy_established': False, 'hallucination_free': False, 'assumptions': ['Exchangeable donors and complete candidate sets from the frozen discovery/response workflow.', 'Independent accurate assays using the same protocol; no tuning on calibration donors.', 'Marginal assay coverage does not establish safety, synthesis feasibility or patient benefit.']}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`fraction`, `len`, `math.isfinite`, `max`, `min`, `predictions.items`, `self.check_donor`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ResponseConformal"]
  C --> M0["__init__"]
  C --> M1["check_donor"]
  C --> M2["intervals"]
  M2 --> M1
```

## ChemoCare

Defined at [onkorag\workflows\chemotherapy.py:158](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/chemotherapy.py:158).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `__init__`

```python
def __init__(self, cfg, offline=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cfg, self.offline, self.cache = (cfg, offline, {})`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `apply`

```python
def apply(self, plan, patient_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `base = {'clinical_release': False, 'physically_synthesized': False}`
- Conditional branch: `plan.status != 'draft' or not any(('CH' in o.therapy.split('+') for o in plan.options))`.
- Conditional branch: `self.offline`.
- Conditional branch: `not self.cfg.chemo_care.inputs_file`.
- Protected execution with handlers for (ValueError, TypeError, KeyError, OSError, AttributeError, ImportError, ProviderError, EgressBlocked).

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{**base, 'status': 'not_indicated'}
{**base, 'status': 'offline_skipped'}
{**base, 'status': 'blocked_missing_omics_inputs'}
{**base, 'status': 'blocked_missing_patient_omics'}
self.run(rows[patient_id])
{**base, 'status': 'blocked_chemo_validation_or_service_error', 'message': 'Check omics, service contracts and independent assay calibration.'}
```


Explicitly raised exceptions:

```python
raise ValueError('Manifest must map patient IDs to research inputs')
```


#### Collaborators and side effects

`Path`, `Path(self.cfg.chemo_care.inputs_file).read_text`, `ValueError`, `any`, `isinstance`, `json.loads`, `o.therapy.split`, `self.run`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run_with_bundle`

```python
def run_with_bundle(self, row, bundle, careplan, *, allow_public_lookup=False)
```

Decorators: none.

Opt-in molecular annotation before the existing native drug workflow.

Public services receive gene names, drug names and variant coordinates.
The sequence is used only when the reviewed design context agrees with
the independently resolved target and chemical identity.

#### Implementation behavior

- Conditional branch: `not self.cfg.chemo_native.enabled`.
- Conditional branch: `allow_public_lookup is not True`.
- `import sys`
- `frontend = Path(__file__).resolve().parents[3] / 'frontend'`
- Conditional branch: `str(frontend) not in sys.path`.
- `from molecular_runtime import runtime_context`
- `from onkorag.integrations.verify_complex import verify_runtime_context`
- `from onkorag.integrations.drug_models import molecule_features`
- `context = runtime_context(bundle, careplan)`
- `verification = verify_runtime_context(context)`
- Conditional branch: `verification.get('status') != 'matched'`.
- `candidate = verification['candidate']`
- `adapted = deepcopy(row)`
- `design = adapted['design_context']`
- Conditional branch: `design['target_id'] not in candidate['uniprot']`.
- Conditional branch: `molecule_features(design['seed_smiles'])[0] != molecule_features(candidate['smiles'])[0]`.
- `design['protein_sequence'] = candidate['protein_sequence']`
- `result = self.run(adapted)`
- `result['molecular_mapping'] = {k: v for k, v in candidate.items() if k not in ('protein_sequence', 'smiles')}`
- `result['molecular_mapping']['status'] = 'single_snv_reference_target_match'`
- `return result`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'blocked_molecular_mapping', 'reason': verification.get('reason'), 'clinical_release': False}
{'status': 'blocked_target_mismatch', 'clinical_release': False}
{'status': 'blocked_ligand_mismatch', 'clinical_release': False}
result
```


Explicitly raised exceptions:

```python
raise ValueError('Molecular mapping requires the native chemotherapy workflow')
raise ValueError('Explicit authorization for public molecular lookups is required')
```


#### Collaborators and side effects

`Path`, `Path(__file__).resolve`, `ValueError`, `candidate.items`, `deepcopy`, `molecule_features`, `runtime_context`, `self.run`, `str`, `sys.path.insert`, `verification.get`, `verify_runtime_context`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, row)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.cfg.chemo_native.enabled`.
- `fields(row, {'donor_id', 'disease_id', 'omics', 'assay_protocol_id'})`
- `donor, disease, protocol = (text(row[k]) for k in ('donor_id', 'disease_id', 'assay_protocol_id'))`
- `omics = validate_omics(row['omics'])`
- `egress = EgressPolicy(self.cfg.privacy.egress_allowlist)`
- Iteration: `stage` over `('design', 'response')`.
- `pipeline_id = chemo_pipeline_id(self.cfg, protocol)`
- `calibration = self.cfg.chemo_care.calibration_file`
- `cp = ResponseConformal(calibration, pipeline_id, self.cfg.chemo_care.alpha_response, self.cfg.chemo_care.max_candidates) if calibration else None`
- Conditional branch: `cp`.
- `key = digest({'row': row, 'pipeline_id': pipeline_id, 'alpha': self.cfg.chemo_care.alpha_response, 'calibration': Path(calibration).read_text(encoding='utf-8') if calibration else None})`
- Conditional branch: `key in self.cache`.
- `def call(stage, inputs):     cfg = self.cfg.chemotherapy[stage]     request = {'schema_version': 'onkorag.chemo/v1', 'stage': stage, 'research_only': True, 'model': cfg.model, 'revision': cfg.revision, 'inputs': inputs}     request['input_hash'] = digest(request)     data = post_json(cfg.endpoint, request, cfg.token(), cfg.timeout, egress)     trace = {k: request[k] for k in ('schema_version', 'stage', 'model', 'revision', 'input_hash')}     if not isinstance(data, dict) or any((data.get(k) != v for k, v in trace.items())) or data.get('status') != 'ok' or (not isinstance(data.get('result'), dict)):         raise ProviderError('Invalid chemotherapy response binding')     return (data['result'], trace)`
- `inputs = {'omics': omics, 'disease_id': disease, 'assay_protocol_id': protocol}`
- `design, design_trace = call('design', {**inputs, 'max_candidates': self.cfg.chemo_care.max_candidates})`
- `fields(design, {'candidates'})`
- `candidates = design['candidates']`
- Conditional branch: `not isinstance(candidates, list) or not 1 <= len(candidates) <= self.cfg.chemo_care.max_candidates`.
- `ids = []`
- Iteration: `c` over `candidates`.
- Conditional branch: `len(ids) != len(set(ids))`.
- `response, response_trace = call('response', {**inputs, 'candidates': [{k: c[k] for k in ('id', 'structure', 'target_ids')} for c in candidates]})`
- `fields(response, {'assay_protocol_id', 'units', 'predictions'})`
- `predictions = response['predictions']`
- Conditional branch: `response['assay_protocol_id'] != protocol or response['units'] != 'viability_fraction' or (not isinstance(predictions, dict)) or (set(predictions) != set(ids))`.
- Iteration: `v` over `predictions.values()`.
- `uncertainty = cp.intervals(predictions, donor) if cp else {'status': 'uncalibrated', 'intervals': None, 'clinical_efficacy_established': False, 'hallucination_free': False}`
- `result = {'status': 'research_candidates_pending_validation', 'clinical_release': False, 'physically_synthesized': False, 'pipeline_id': pipeline_id, 'candidates': candidates, 'evidence_status': 'model_proposed_references_unverified', 'response': response, 'uncertainty': uncertainty, 'provenance': {'design': design_trace, 'response': response_trace}}`
- `self.cache[key] = deepcopy(result)`
- `return result`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
run_native(self.cfg, row, self.cache)
deepcopy(self.cache[key])
result
```


Explicitly raised exceptions:

```python
raise ValueError('Deploy and enable both research services')
raise ValueError('Use HTTPS without endpoint credentials')
raise ValueError('Invalid candidate count')
raise ValueError('Candidate requires targets and reference identifiers')
raise ValueError('Duplicate candidate IDs')
raise ValueError('Response assay or candidate identity mismatch')
```


#### Collaborators and side effects

`EgressPolicy`, `Path`, `Path(calibration).read_text`, `ResponseConformal`, `ValueError`, `asset`, `call`, `chemo_pipeline_id`, `cp.check_donor`, `cp.intervals`, `deepcopy`, `digest`, `egress.check`, `fields`, `fraction`, `ids.append`, `isinstance`, `len`, `number`, `predictions.values`, `run_native`, `set`, `text`, `urlparse`, `validate_omics`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ChemoCare"]
  C --> M0["__init__"]
  C --> M1["apply"]
  M1 --> M3
  C --> M2["run_with_bundle"]
  M2 --> M3
  C --> M3["run"]
```
