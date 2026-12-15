# onkorag\workflows\trajectory_harness.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\workflows\trajectory_harness.py](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/trajectory_harness.py)
Source SHA-256: `8bccdfcd3085f11ac1efec66b4946790a8219f7f6acf752cab38b79c07d2877c`

## Module documentation

Reconcile parallel longitudinal trial models and the cBioPortal molecular workflow.

## TrajectoryHarness

Defined at [onkorag\workflows\trajectory_harness.py:153](C:/Users/radur/Desktop/onkorag/src/onkorag/workflows/trajectory_harness.py:153).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `cohort_bridge.Harness`.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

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
- `self.runtime = {p: version(p) for p in ('numpy', 'pyarrow', 'scipy', 'scikit-learn')}`
- `self.runtime['python'] = sys.version.split()[0]`
- `self.code = {}`
- `package = Path(__file__).parent`
- Iteration: `(stage, names)` over `{'projection': ['tumor_trajectories.py'], 'trajectory': ['tumor_trajectories.py'], 'toxicity': ['tumor_trajectories.py'], 'imaging': ['trajectory_masks.py'], 'imaging_timeline': ['trajectory_timeline.py', 'trajectory_masks.py', 'tumor_trajectories.py'], 'cellgamma_forecast': ['cellgamma_trajectory.py', 'clinical_forecast.py', 'cellgamma_adapter.py', 'tumor_trajectories.py'], 'cellgemma_forecast': ['cellgemma_trajectory.py', 'cellgemma_evidence.py', 'cellgemma_reference.py', 'cellgemma_decoder_numpy.py', 'cellgemma_feature.py', 'tumor_trajectories.py'], 'molecular': ['trajectory_molecular.py', 'cellgemma_replay.py', '../research/reconstruction_evidence.py', '../imaging/fold_features.py']}.items()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `Store`, `json_digest`, `self.store.digest`, `sys.version.split`, `version`, `{'projection': ['tumor_trajectories.py'], 'trajectory': ['tumor_trajectories.py'], 'toxicity': ['tumor_trajectories.py'], 'imaging': ['trajectory_masks.py'], 'imaging_timeline': ['trajectory_timeline.py', 'trajectory_masks.py', 'tumor_trajectories.py'], 'cellgamma_forecast': ['cellgamma_trajectory.py', 'clinical_forecast.py', 'cellgamma_adapter.py', 'tumor_trajectories.py'], 'cellgemma_forecast': ['cellgemma_trajectory.py', 'cellgemma_evidence.py', 'cellgemma_reference.py', 'cellgemma_decoder_numpy.py', 'cellgemma_feature.py', 'tumor_trajectories.py'], 'molecular': ['trajectory_molecular.py', 'cellgemma_replay.py', '../research/reconstruction_evidence.py', '../imaging/fold_features.py']}.items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `process`

```python
def process(self, job)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `spec = read_json(job)`
- Conditional branch: `spec['schema'] != 'trajectory-study.v1'`.
- `paths = {k: cohort_bridge.resolve(job.parent, v) for k, v in spec.items() if k != 'schema'}`
- `data, report = (paths['data'], paths['molecular_report'])`
- `extra, toxicity, cells, snapshot = (paths[k] for k in ('cohorts', 'toxicity', 'conditions', 'snapshot'))`
- `def inputs(stage):     if stage == 'imaging':         return trajectory_masks.files(paths['pilot_masks'])     if stage == 'trajectory':         return [*(data / f'v25/{table}/000000000000.parquet' for table in ('ispy1_clinical', 'ispy2_clinical', 'acrin_6698_clinical')), data / 'FFCD-longitudinal.csv', *sorted(extra.glob('*.json'))]     if stage == 'toxicity':         return [data / 'NCT00861705-AE.json', data / 'PMC11458724-eutils.ncbi.nlm.nih.gov.xml', *sorted(toxicity.glob('*.json'))]     return [report, report.parent / 'variants.json', report.parent / 'predictions.jsonl', paths['fold'], data / 'PIK3CA-alphafold.json', data / 'AF-P42336-F1-model_v6.pdb', *sorted(cells.glob('*.json')), *sorted((p for p in snapshot.rglob('*') if p.is_file()))]`
- `def run(name, producer):      def signature():         return {str(p): self.store.digest(p) for p in inputs(name)}     try:         before = signature()          def produce(folder):             value = producer(folder)             if before != signature():                 raise OSError('Branch inputs changed during processing')             return value         return (self.stage(name, {'inputs': before}, produce), None)     except Exception as exc:         return (None, f'{type(exc).__name__}: {exc}')`
- `producers = {'trajectory': lambda out: trial_series(data, extra, out), 'toxicity': lambda out: safety(data, toxicity, out), 'molecular': lambda out: trajectory_molecular.map_structures(report, paths['fold'], data / 'PIK3CA-alphafold.json', data / 'AF-P42336-F1-model_v6.pdb', cells, snapshot, out)}`
- Conditional branch: `'pilot_masks' in paths`.
- Context-managed execution: `ThreadPoolExecutor(max_workers=len(producers))`.
- `stages = {k: str(a.directory) for k, (a, _) in results.items() if a}`
- `errors = {k: e for k, (_, e) in results.items() if e}`
- Conditional branch: `'trajectory' in stages and 'molecular' in stages`.
- Conditional branch: `'imaging' in stages and 'trajectory' in stages and ('spatial_comparison' in paths) and ('reference_source' in paths)`.
- Conditional branch: `'trajectory' in stages and 'cellgamma_eligibility' in paths and ('cellgamma_comparator' in paths)`.
- Conditional branch: `'trajectory' in stages and 'cellgemma_status' in paths`.
- Conditional branch: `read_json(job) != spec`.
- `return {'status': 'failed' if errors else 'published', 'stages': stages, 'errors': errors, 'scope': 'longitudinal trial forecasts and independently indexed cBioPortal molecular evidence'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'failed' if errors else 'published', 'stages': stages, 'errors': errors, 'scope': 'longitudinal trial forecasts and independently indexed cBioPortal molecular evidence'}
```


Explicitly raised exceptions:

```python
raise ValueError('Expected trajectory-study.v1')
raise OSError('Specimen baseline changed during projection')
raise OSError('Timeline inputs changed during publication')
raise OSError('Candidate inputs changed during publication')
raise OSError('Study job changed during run')
```


#### Collaborators and side effects

`OSError`, `ThreadPoolExecutor`, `ValueError`, `candidate_signature`, `cellgemma_signature`, `cohort_bridge.resolve`, `contexts`, `f.result`, `futures.items`, `len`, `paths.get`, `pool.submit`, `producers.items`, `read_json`, `results.items`, `self.stage`, `spec.items`, `str`, `timeline_signature`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["TrajectoryHarness"]
  C --> M0["__init__"]
  C --> M1["process"]
```
