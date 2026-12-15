# onkorag\workflows\cohort_bridge.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\workflows\cohort_bridge.py](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/cohort_bridge.py)
Source SHA-256: `0ffa8d4e5f3d7409746adea64a6003c8343a5830c8e4eda88520a456cd89e3d0`

## Module documentation

Reconcile renderer, treatment and research artifacts for an inbox of cohort requests.

## Harness

Defined at [onkorag\workflows\cohort_bridge.py:71](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/cohort_bridge.py:71).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 5. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.code`, `self.runtime`, `self.store`.

### Method `__init__`

```python
def __init__(self, state)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.store = Store(state)`
- `self.code = {}`
- Iteration: `(stage, names)` over `SOURCES.items()`.
- `self.runtime = {pkg: version(pkg) for pkg in ('numpy', 'scipy', 'scikit-learn')}`
- `self.runtime['python'] = sys.version.split()[0]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`SOURCES.items`, `Store`, `json_digest`, `self.store.digest`, `sys.version.split`, `version`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `stage`

```python
def stage(self, name, inputs, produce)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `identity = {'code': self.code[name], 'runtime': self.runtime, **inputs}`
- `return self.store.stage(name, identity, produce)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.store.stage(name, identity, produce)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.store.stage`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `build`

```python
def build(self, base, recipe)
```

Decorators: none.

Materialize an offline reconstruction when a request supplies crawler source data.

#### Implementation behavior

- `from onkorag.research.tissue_calibration import calibrate`
- `from onkorag.research.tumor_reconstruction import run`
- Conditional branch: `not isinstance(recipe, dict) or set(recipe) - {'source', 'gene', 'folds', 'slides', 'size', 'steps', 'volumes', 'seed'}`.
- `source = resolve(base, recipe['source'])`
- `gene = recipe['gene']`
- Conditional branch: `not isinstance(gene, str) or not gene`.
- Conditional branch: `not isinstance(recipe.get('folds', []), list)`.
- `folds = [resolve(base, f) for f in recipe.get('folds', [])]`
- `slides = resolve(base, recipe['slides']) if recipe.get('slides') else None`
- `receipt = source / 'modality-fetch.json'`
- `counts = read_json(receipt)['modality']`
- `inputs = [receipt, source / 'samples.json', source / 'study.json', *folds]`
- Iteration: `assay` over `('mutation', 'cna', 'mrna', 'methylation', 'protein')`.
- Conditional branch: `slides`.
- `params = {name: recipe.get(name, default) for name, default in (('size', 24), ('steps', 12), ('seed', 7), ('volumes', 3))}`
- Conditional branch: `any((type(value) is not int for value in params.values())) or params['size'] < 8 or params['steps'] < 1 or (params['volumes'] < 0)`.
- `def hashes():     return {str(p): self.store.digest(p) for p in inputs}`
- `before = hashes()`
- `def generate(stage):     models = stage / 'models'     molecular = run(source, models, gene, folds=folds, **params)     tissue = calibrate(molecular, slides, volumes=params['volumes']) if slides else None     if hashes() != before:         raise OSError('Crawler inputs changed during reconstruction')     return {'molecular': str((molecular / 'report.json').relative_to(stage)), 'tissue': str(tissue.relative_to(stage)) if tissue else None}`
- `artifact = self.stage('reconstruct', {'sources': before, 'gene': gene, 'params': params, 'fold_order': list(map(str, folds))}, generate)`
- `return (artifact.directory / artifact.result['molecular'], artifact.directory / artifact.result['tissue'] if artifact.result['tissue'] else None)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
(artifact.directory / artifact.result['molecular'], artifact.directory / artifact.result['tissue'] if artifact.result['tissue'] else None)
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid reconstruction recipe')
raise ValueError('Missing target gene')
raise ValueError('folds must be a list of file paths')
raise ValueError('Reconstruction expects integer parameters, size >= 8, steps >= 1 and volumes >= 0')
```


#### Collaborators and side effects

`ValueError`, `any`, `hashes`, `inputs.append`, `isinstance`, `list`, `map`, `params.values`, `read_json`, `recipe.get`, `resolve`, `self.stage`, `set`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `process`

```python
def process(self, job)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `base = job.parent`
- `spec = read_json(job)`
- Conditional branch: `not isinstance(spec, dict) or spec.get('schema') != 'cohort-bridge.v1' or set(spec) - {'schema', 'session', 'reconstruct', 'renderer_run', 'tissue_report', 'study_dir', 'source_metadata', 'treatment_evidence', 'treatment_catalog'}`.
- Conditional branch: `sum((k in spec for k in ('session', 'renderer_run', 'reconstruct'))) != 1`.
- Conditional branch: `'tissue_report' in spec and 'renderer_run' not in spec`.
- `study = None`
- `pending_study = False`
- Conditional branch: `'session' in spec`.
- Conditional branch: `'study_dir' in spec`.
- `molecular = report_path(molecular)`
- `tissue = report_path(tissue) if tissue else None`
- `metadata = resolve(base, spec['source_metadata']) if spec.get('source_metadata') else None`
- `def renderer_inputs():     values = {k: manifest_signature(p, self.store.digest, 'files') for k, p in (('molecular', molecular), ('tissue', tissue)) if p is not None}     if metadata:         values['source_metadata'] = [str(metadata), self.store.digest(metadata)]     return values`
- `r_inputs = renderer_inputs()`
- `def verify_geometry(_):     result = describe_renderer(molecular, tissue, source_metadata=metadata)     if renderer_inputs() != r_inputs:         raise OSError('Renderer inputs changed during verification')     return result`
- `renderer = self.stage('renderer', r_inputs, verify_geometry)`
- `evidence_file = resolve(base, spec['treatment_evidence']) if 'treatment_evidence' in spec else None`
- `catalog = resolve(base, spec['treatment_catalog']) if spec.get('treatment_catalog') else None`
- `def current_evidence():     return collect_evidence(renderer.result, evidence_file, catalog)`
- `evidence = current_evidence()`
- `treatment = self.stage('treatment', {'renderer': renderer.key, 'evidence': json_digest(evidence)}, lambda _: assess_treatment(renderer.result, evidence))`
- `def study_input():     return manifest_signature(study / 'checksums.json', self.store.digest, None) if study else None`
- `study_sig = study_input()`
- `def publish(output):     result = publish_research(renderer.result, treatment.result, study, output)     if study_input() != study_sig:         raise OSError('Study export changed during publication')     return result`
- `research = self.stage('research', {'renderer': renderer.key, 'treatment': treatment.key, 'study': study_sig}, publish)`
- Conditional branch: `r_inputs != renderer_inputs() or study_sig != study_input() or json_digest(evidence) != json_digest(current_evidence()) or (read_json(job) != spec) or ('session' in spec and read_json(pointer) != session)`.
- `stages = {name: str(artifact.directory) for name, artifact in (('renderer', renderer), ('treatment', treatment), ('research', research))}`
- `status = 'complete' if treatment.result['status'] == 'linked' else 'awaiting_evidence'`
- `return {'status': 'waiting_input' if pending_study else status, 'pending_study': pending_study, 'stages': stages, 'treatment_status': treatment.result['status'], 'evidence_inbox': str(evidence_file) if evidence_file else None, 'evidence_catalog': str(catalog) if catalog else None, 'requests': str(research.directory / research.result['evidence_requests']), 'hypotheses': str(research.directory / research.result['hypotheses']), 'experiment_queue': str(research.directory / research.result['experiment_queue']), 'missing': treatment.result['missing_inputs']}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'waiting_input' if pending_study else status, 'pending_study': pending_study, 'stages': stages, 'treatment_status': treatment.result['status'], 'evidence_inbox': str(evidence_file) if evidence_file else None, 'evidence_catalog': str(catalog) if catalog else None, 'requests': str(research.directory / research.result['evidence_requests']), 'hypotheses': str(research.directory / research.result['hypotheses']), 'experiment_queue': str(research.directory / research.result['experiment_queue']), 'missing': treatment.result['missing_inputs']}
```


Explicitly raised exceptions:

```python
raise ValueError('Invalid cohort-bridge.v1 request')
raise ValueError('Choose one of session, renderer_run or reconstruct')
raise ValueError('tissue_report accompanies an explicit renderer_run')
raise FileNotFoundError(f'Waiting for completed variant_mapping receipt in {pointer}')
raise OSError('Published input changed during reconciliation; retry with the next snapshot')
```


#### Collaborators and side effects

`FileNotFoundError`, `OSError`, `ValueError`, `current_evidence`, `isinstance`, `json_digest`, `read_json`, `renderer_inputs`, `report_path`, `resolve`, `self.build`, `self.stage`, `session.get`, `set`, `spec.get`, `str`, `study_input`, `sum`, `upstream.get`, `variant.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `cycle`

```python
def cycle(self, inbox)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not inbox.is_dir()`.
- `summaries = {}`
- Context-managed execution: `acquire_slot(self.store.root / 'owner', slots=1)`.
- `return summaries`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
summaries
```


Explicitly raised exceptions:

```python
raise FileNotFoundError(f'Request inbox does not exist: {inbox}')
raise ValueError('This state directory belongs to another request inbox')
```


#### Collaborators and side effects

`(self.store.root / 'cases').glob`, `FileNotFoundError`, `ValueError`, `acquire_slot`, `binding.exists`, `inbox.glob`, `inbox.is_dir`, `inbox.resolve`, `old.get`, `old.items`, `path.resolve`, `previous_case`, `print`, `read_json`, `self.process`, `sorted`, `str`, `timestamp`, `type`, `write_json`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Harness"]
  C --> M0["__init__"]
  C --> M1["stage"]
  C --> M2["build"]
  M2 --> M1
  C --> M3["process"]
  M3 --> M2
  M3 --> M1
  C --> M4["cycle"]
  M4 --> M3
```
