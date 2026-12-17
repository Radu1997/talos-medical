# TALOS — research prototype

**Status: research only. `clinical_release: false`. Not a medical device. Not for
diagnosis, treatment selection, patient counselling or clinical use.**
OnkoRAG is a reproducible research harness for oncology evidence and synthetic
patient modelling. It combines:
- measured and synthetic tumour-burden trajectories;
- AlphaGenome variant/regulatory evidence;
- Boltz structural evidence;
- CellGemma cell-line perturbation evidence;
- drug-candidate generation and property triage;
- synthetic randomized trials and policy evaluation;
- FHIR Bundles with oncology and non-oncology observations.
The repository deliberately separates **measured**, **model-generated**,
**simulated** and **unavailable** evidence. Missing data is never silently
imputed.

## Spatial/protein evidence registry — 14 December 2026

The read-only preparation adapter in `evaluation/spatial_protein_claims.py`
verifies the active Q2 preparation report and ISPY1_1002 spatial manifest before
emitting nine scientific claim records. It checks source bytes,
output/configuration identity, assessment and dependency hashes, complete origin
maps, unavailable-support masks, and patient/donor-separated evaluation designs.

All nine current claims remain **`blocked`**, with **`clinical_release=false`**.
The measured MRI and expert tumour annotation do not turn the synthetic spatial
transcriptomics into an observed assay. The adapter has no scientific
qualification or promotion operation; a valid evaluation design is not a
biological result.

Newly observed focused results:

| Check | Result |
|---|---:|
| Registry acceptance tests | **17 passed** |
| Combined spatial suite, including those 17 tests | **78 passed** |
| Q2 phosphorylation regressions | **40 passed** |
| Legacy readiness/acquisition tests | **14 passed** |

These are focused software checks, not a new whole-repository test total or
biological validation. Run the registry tests from the workspace root with:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_spatial_protein_claim_registry.py -q
```

See the [claim registry specification](docs/spatial-protein-claim-registry-spec.md)
and [acceptance and blocker report](docs/spatial-protein-acceptance-report.md)
for source identities, verification scope and remaining evidence requirements.

## Hybrid modified-candidate + mRNA vaccine model — 17 December 2026

The research pipeline now includes a hybrid vaccine branch:

- 1,000 synthetic scenarios (`experiments/hybrid-vaccine-scenarios/`) split into
  600 hybrid, 200 vaccine-only, 150 analog-only and 50 no-viable cases with
  constraint checks.
- Patient-specific MHC-I neoantigen selection with `mhcflurry`; mutant/wild-type
  binding ratio and AlphaGenome regulatory scores are recorded.
- Boltz canonical-structure pLDDT is reported at mutation residues and used as
  a target-engagement factor; no mutant structure or affinity claim is made.
- Cached CellGemma analog receipts provide an analog-response factor.
- An in-silico mRNA construct includes a tPA signal peptide, 9-mer epitopes,
  AAY linkers, a PADRE MHC-II helper and human-preferred codons.
- The reduced-order simulation now includes:
  - subclonal antigen-loss and B2M/HLA-loss escape;
  - Treg/MDSC suppression, T-cell exhaustion and checkpoint-blockade arms;
  - vaccine manufacturing delay (28 days) and LNP biodistribution;
  - MHC-II/CD4 help through a synthetic PADRE helper;
  - untreated, analog-only, vaccine-only, hybrid, hybrid-no-delay and
    checkpoint arms.
- Calibration is explicit: the measured parent lapatinib hERG label supports
  toxicity plausibility, but there is no matching measured analog potency,
  vaccine immunogenicity or patient response data. The model is marked
  `partial_parent_hERG_support` and is not fully calibrated.
- Global sensitivity analysis (`experiments/vaccine-sensitivity/`) and an
  external-validation audit (`experiments/vaccine-external-validation/`) are
  included. External validation is partial: only toxicity endpoints have
  held-out test metrics; the hybrid vaccine model itself is blocked.
- All outputs remain `clinical_release: false`; no clinical recommendation is
  issued.
- The full analysis suite (`experiments/vaccine-analysis-suite/`) now includes:
  - cohort-level simulation of all 1,000 scenarios;
  - 1,000-sample Monte Carlo uncertainty intervals;
  - a 1,050-point threshold grid over occupancy, ICD, vaccine fitness and delay;
  - ablation of escape, exhaustion, checkpoint, LNP, CD4 help and manufacturing delay;
  - manufacturing-delay and antigen/HLA-loss sweeps;
  - shuffled-neoantigen, zero-T-cell-killing and zero-vaccine-fitness negative controls;
  - subgroup analysis by scenario class;
  - additive and multiplicative interaction analysis.
- Key cohort result: hybrid beat both monotherapies in 800/1,000 scenarios
  (600/600 hybrid, 200/200 vaccine-only, 0/150 analog-only, 0/50 no-viable).
- Monte Carlo median day-84 volumes: hybrid 21.37 cm3, analog-only 23.03 cm3,
  vaccine-only 34.59 cm3. The model is an assumption simulation, not a response
  prediction.
- Threshold grid: hybrid beat both monotherapies in 57.1% of 1,050 grid points;
  no advantage was found at 70-84 days of manufacturing delay or zero vaccine
  fitness. Occupancy and ICD were flat under the current model assumptions.
- Negative controls: zero T-cell killing and zero vaccine fitness both returned
  21.62 cm3 versus 19.09 cm3 for the baseline hybrid arm.
- Interaction: multiplicative observed/expected ratio 1.028; additive
  difference +2.59 cm3. The model does not demonstrate synergy.

### Virtual wet-lab — 18 December 2026

A computational wet-lab suite now simulates an 8-point, 3-replicate SK-BR-3
dose-response experiment with viability, target occupancy, TMDD, ICD, T-cell
and LNP readouts. It is explicitly marked `wet_lab_executed: false` and
`measured: false`.

- Analog IC50: 3.95 nM; lapatinib IC50: 0.14 uM.
- Safe-dose occupancy: 0.411; TMDD median: 0.043.
- ICD peak: 0.440 against an assumed 0.5 threshold.
- Simulated ELISpot: 49.5 spots/1e5; simulated IFN-gamma: 248 pg/mL.
- LNP calibration remains blocked.
- Outputs: `experiments/virtual-wet-lab/VAX-00000/summary.json`,
  `dose_response.csv` and `plate_map.csv`.

Run it with:

```powershell
.\.venv\Scripts\python.exe -B -m onkorag.workflows.virtual_wet_lab
```

### Cohort PK feasibility and paper chapter 2 — 17 December 2026

- ERBB2 cohort PK feasibility: 200 scenarios; 160/200 above 0.3 simple
  occupancy; 0/200 above 0.3 under the optional TMDD model. Only ERBB2 is
  PK-supported; 800 non-ERBB2 scenarios are marked unsupported.
- Lapatinib PK calibration check: model Cmax 2.591 -> 2.43 mg/L; half-life
  23.98 h; Cmax was used for calibration, so this is not independent external
  validation.
- MHC-II/CD4 interface added: patient HLA-II typing and a validated MHC-II
  predictor are unavailable, so the patient-specific CD4 component is explicitly
  blocked; PADRE remains a synthetic helper.
- Paper chapter 2, “Open problems and how we address them,” written at
  `exports/deepseek/harness/PAPER-CHAPTER-2-OPEN-PROBLEMS-2026-12-17.md`.

### Preclinical computational steps 1–4 — 17 December 2026

These are in-silico versions; no wet-lab assay was run.

- **Step 1 — TMDD sensitivity:** simple safe-dose occupancy 0.411; TMDD median
  0.043 (p5 0.006, p95 0.138); 0% of 256 parameter sets above 0.3. TMDD
  remains the dominant uncertainty.
- **Step 2 — target engagement simulation:** analog peak occupancy 0.411 versus
  lapatinib 0.130; pathway-suppression proxy 0.451. No CETSA/NanoBRET or
  pERBB2/pERK assay.
- **Step 3 — exposure-linked ICD simulation:** peak ICD score 0.440 versus an
  assumed threshold 0.5; required occupancy 0.577. Safe dose would fail the
  assumed ICD threshold.
- **Step 4 — LNP/mRNA sensitivity:** peak antigen median 0.493 (p5 0.183,
  p95 1.742); calibration blocked by absence of measured LNP biodistribution.
  Translation, lymph clearance, antigen degradation and depot-to-lymph are
  the strongest sensitivities.
- Artifact: `experiments/preclinical-steps/summary.json`.

### PK/PD phases 0–2 — 17 December 2026

- **Phase 0:** added lapatinib and the `343944a27f28e035` analog to the PK
  schema. Lapatinib reference Cmax is 2.43 mg/L; the analog is a parent-proxy
  with no measured PK. Only the modified-candidate condition is allowed to
  drive a hybrid case.
- **Phase 1:** two-compartment plasma model, free-tumor concentration and
  time-varying target occupancy; optional TMDD ODE; active-metabolite effective
  IC50; occupancy-linked drug kill.
- **Phase 2:** LNP/mRNA compartments (injection site, lymph node, plasma,
  liver, spleen), antigen translation/degradation, and prime/boost anti-PEG
  attenuation.
- Experiment (`experiments/hybrid-pk-experiment/`):
  - standard lapatinib 1,250 mg: peak simple occupancy 0.13 → insufficient;
  - analog 1,250 mg: occupancy 0.84 → too toxic at full dose;
  - analog safe dose 165.4 mg: occupancy 0.41 → hybrid-feasible simple PK;
  - analog 50 mg: occupancy 0.17 → insufficient exposure;
  - optional TMDD lowers occupancy substantially (safe-dose peak 0.046),
    flagging TMDD as a major uncertainty;
  - PK-derived occupancy changed the day-84 hybrid result from 19.09 cm3
    (static scenario) to 20.43 cm3; adding the LNP profile changed it only
    slightly (20.43 cm3).
- Calibrated exposure with the new lapatinib entry remains insufficient:
  ratio 0.149 versus IC50.
- End-to-end condition mapping is in
  `experiments/hybrid-pk-experiment/summary.json` and
  `tests/test_pk_hybrid_experiment.py`.

Run the PK experiment:

```powershell
.\.venv\Scripts\python.exe -B -m onkorag.workflows.pk_hybrid_experiment
```

Commands (from the workspace root):

```powershell
$env:PYTHONPATH = "src"
$env:MHCFLURRY_DATA_DIR = "$PWD\.mhcflurry-data"
.\.venv\Scripts\python.exe -B -m onkorag.workflows.hybrid_vaccine_scenarios
.\.venv\Scripts\python.exe -B scripts\run_vaccine_design.py
.\.venv\Scripts\python.exe -B scripts\run_vaccine_sensitivity.py
.\.venv\Scripts\python.exe -B scripts\run_vaccine_external_validation.py
.\.venv\Scripts\python.exe -B scripts\run_vaccine_analysis_suite.py
```

## Quick start
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -q tests
```
Current suite:
```text
74 passed
```
## What the current pipeline does
### 1. Synthetic linked patient cohort
A 1,000-person cohort with:
- 1,000 synthetic RNA rows on a 19,720-gene axis;
- 4,000 dated FTV visits;
- patient-specific AlphaGenome-style \(A\), Boltz-style \(B\), and CellGemma
  reference-projection \(M\);
- synthetic regimen, exposure and outcomes;
- 1,000 FHIR Bundles;
- 10,000 non-oncology laboratory observations.
All records carry:
```text
synthetic_person = true
same_patient = false
eligible_for_training = false
clinical_release = false
```
Generate:
```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -B -m onkorag.workflows.synthetic_patient_cohort --n 1000
```
Artifacts:
- `experiments/synthetic-patient-cohort-1000/cohort.jsonl`
- `experiments/synthetic-patient-cohort-1000/timeline.jsonl`
- `experiments/synthetic-patient-cohort-1000/rna.npz`
- `experiments/synthetic-patient-cohort-1000/fhir.ndjson`
### 2. Synthetic patient model
A ridge model predicting day-84 FTV from baseline, pathology, \(A\), \(B\), and
\(M\).
| Test | Result |
|---|---:|
| In-generator MAE | **0.0228** |
| Train A → test B MAE | **0.0438** |
| Train B → test A MAE | **0.0317** |
| Mean-ratio baseline | 1.08–1.43 |
Train and freeze:
```powershell
.\.venv\Scripts\python.exe -B scripts\train_synthetic_patient_model.py
.\.venv\Scripts\python.exe -B scripts\build_model_registry.py
.\.venv\Scripts\python.exe -B scripts\verify_model_registry.py
```
Model registry:
- `experiments/synthetic-patient-model/registry.json`
- `experiments/synthetic-patient-model/registry-verification.json`
### 3. Synthetic randomized trial and policy harness
Three arms: A, B, A+B. The policy harness selects an arm from patient features and
evaluates counterfactual policy value on held-out patients.
```powershell
.\.venv\Scripts\python.exe -B -m onkorag.workflows.synthetic_rct
.\.venv\Scripts\python.exe -B scripts\run_synthetic_rct_policy.py
```
Synthetic policy result:
| Estimator | Day-84 FTV |
|---|---:|
| Best fixed arm | 17.277 |
| Learned policy | **16.049** |
| Oracle | 16.048 |
| Permuted-treatment control | 17.596 |
Toxicity remains `unevaluable`.
Artifacts:
- `experiments/synthetic-rct/`
- `experiments/synthetic-rct/policy-evaluation.json`
### 4. CellGemma matched assay
Matched HS-578T plate-2 assay:
| Sample | Role | Cells |
|---|---|---:|
| `smp_1685` | vehicle | 1,994 |
| `smp_1686` | vehicle | 1,837 |
| `smp_1623` | paclitaxel 0.5 µM | 2,317 |
1,024-token matched generation:
| Estimator | MAE |
|---|---:|
| Zero change | 0.008064 |
| Mean shift | **0.007214** |
| CellGemma | 0.007745 |
The run has an exact prompt, decoder replay error \(2.98 \times 10^{-7}\), 512
signed entries, and **no natural terminator**. It is exploratory and not
promotable.
Artifacts:
- `experiments/composite-molecular-trajectories/e4b-hs578t-matched-1024-receipt.json`
- `experiments/composite-molecular-trajectories/e4b-hs578t-matched-1024-evaluation.json`
- `experiments/composite-molecular-trajectories/e4b-holdout-protocol.json`
### 5. AlphaGenome, Boltz and candidate ranking
The candidate workflow joins:
- AlphaGenome donor score \(A\);
- CellGemma baseline embedding norm;
- fluorinated paclitaxel analogs;
- structural-alert and property triage.
```powershell
.\.venv\Scripts\python.exe -B -m onkorag.workflows.molecular_candidate_workflow
```
Output: `experiments/molecular-candidate-workflow/rankings.json`
Coverage:
- 24 composite donors;
- AlphaGenome available for 16/24;
- CellGemma embeddings for 24/24;
- 6 candidates per patient.
The score is a **hypothesis priority**, not binding.
### 6. Drug-candidate generation
```powershell
.\.venv\Scripts\python.exe -B scripts\prepare_docking_harness.py
```
Supports aromatic fluorination, methylation and hydroxylation via RDKit, plus:
- canonical deduplication;
- molecular properties;
- PAINS/BRENK/NIH structural alerts;
- in-silico toxicity triage.
Artifact: `experiments/drug-candidates/candidates.json`
Binding is **not measured**.
### 7. Docking harness
PDB 1JFF tubulin–paclitaxel structure, TA1 positive control, and candidate
conformers are prepared. AutoDock Vina is used for the TA1 crystal-pose control.
```powershell
.\.venv\Scripts\python.exe -B scripts\run_docking_crystal_control.py
```
Artifacts:
- `experiments/docking-harness/positive-control-crystal.json`
- `experiments/docking-harness/vina-crystal.log`
The positive-control affinity is **−7.753 kcal/mol**, but symmetry-corrected RMSD
has not been computed. Candidate docking is not validated.
### 8. FHIR observations
Every synthetic FHIR Bundle includes ten LOINC-coded laboratory observations:
hemoglobin, WBC, platelets, creatinine, ALT, AST, bilirubin, glucose, sodium and
potassium.
Each has a reference range, UCUM unit, synthetic tag, and:
```text
meta.source = urn:onkorag:source:non-oncology-lis
```
Module: `src/onkorag/workflows/non_oncology_observations.py`
## Repository layout
```text
src/onkorag/
  integrations/        pure gates and research adapters
  workflows/           cohort, model, RCT, candidate and FHIR workflows
  research/            legacy research modules (mostly archived)
  imaging/             legacy imaging (MRI/VAE removed)
scripts/               data acquisition, training, validation and cleanup
tests/                 74 current pipeline tests
experiments/           generated artifacts and receipts
exports/deepseek/      reports and work orders
archive/               reversible cleanup of retired modules and tests
data/                  source data, caches and audit manifests
```
## Commands
```powershell
# all current tests
.\.venv\Scripts\python.exe -B -m pytest -q tests
# regenerate synthetic cohort
.\.venv\Scripts\python.exe -B -m onkorag.workflows.synthetic_patient_cohort --n 1000
# generator B
.\.venv\Scripts\python.exe -B -m onkorag.workflows.synthetic_generator_b --n 1000
# cross-generator validation
.\.venv\Scripts\python.exe -B scripts\run_generator_disjoint_validation.py
# counterfactual biochemistry test
.\.venv\Scripts\python.exe -B scripts\run_biochemistry_identifiability.py
# stress and negative controls
.\.venv\Scripts\python.exe -B scripts\run_misspecification_stress.py
.\.venv\Scripts\python.exe -B scripts\run_negative_controls.py
# prediction intervals
.\.venv\Scripts\python.exe -B scripts\run_prediction_intervals.py
# agent gates
.\.venv\Scripts\python.exe -B scripts\run_agent_gates.py
# decision gate
.\.venv\Scripts\python.exe -B scripts\run_decision_gate.py
```
## What works
- reproducible synthetic cohort generation;
- patient-disjoint model training and inference;
- model registry and hash verification;
- cross-generator transfer under a shared mechanism;
- counterfactual response checks;
- FHIR generation and link auditing;
- structural-alert and property triage;
- docking input preparation;
- treatment-policy harness on a synthetic RCT.
## What does not work yet
- real-patient prediction;
- external validation;
- full CellGemma natural termination;
- a patient-compatible CellGemma RNA assay;
- measured binding for any candidate;
- candidate synthesis;
- cell, animal or human toxicity;
- synergy;
- treatment recommendation;
- clinical release.
## Key limitations
- The synthetic model learns the generator. Near-perfect in-generator metrics are
  not biological evidence.
- Cross-generator transfer works only when the biochemical and kinetic laws are
  shared.
- AlphaGenome scores regulatory effects, not drug binding.
- Boltz structures are not response labels.
- CellGemma is cell-line evidence, not patient evidence.
- Docking is a hypothesis; binding must be measured.
- All FHIR observations and outcomes are synthetic.
## Documentation
Current reports:
- [Source cleanup audit](exports/deepseek/harness/SRC-CLEANUP-AUDIT-2026-12-07.md)
- [Synthetic patient cohort](exports/deepseek/harness/SYNTHETIC-PATIENT-COHORT-1000-2026-12-06.md)
- [Synthetic patient model](exports/deepseek/harness/SYNTHETIC-PATIENT-MODEL-2026-12-06.md)
- [Generator-disjoint validation](exports/deepseek/harness/GENERATOR-DISJOINT-VALIDATION-2026-12-06.md)
- [Biochemistry identifiability](exports/deepseek/harness/BIOCHEMISTRY-IDENTIFIABILITY-2026-12-06.md)
- [Harness hardening](exports/deepseek/harness/HARNESS-HARDENING-2026-12-06.md)
- [Synthetic RCT and policy](exports/deepseek/harness/SYNTHETIC-RCT-POLICY-2026-12-06.md)
- [AlphaGenome + CellGemma workflow](exports/deepseek/harness/ALPHAGENOME-CELLGEMMA-WORKFLOW-2026-12-06.md)
- [Drug candidates and FHIR labs](exports/deepseek/harness/DRUG-CANDIDATES-AND-FHIR-LABS-2026-12-06.md)
- [Docking harness](exports/deepseek/harness/DOCKING-HARNESS-2026-12-06.md)
- [Limits and workflow](exports/deepseek/harness/LIMITS-ROOT-CAUSE-AND-WORKFLOW-2026-12-06.md)
## Data policy
- No fabricated molecular scores.
- No random imputation of missing biology.
- Missing values remain null or explicitly unavailable.
- Every synthetic record is labelled.
- Every archived module remains recoverable under `archive/`.
## License and use
Research prototype. No clinical warranty. Do not use for patient care.
