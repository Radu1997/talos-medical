# Reasoning-model handoff: spatial/protein preparation claim registry

Prepared 15 December 2026 for reasoning and supervision of the next evidence decision.

## Current state and next decision

**The read-only preparation software is complete; every current scientific claim remains blocked.** The adapter verifies existing Q2 and spatial preparation sources and emits nine blocked claims with `clinical_release=false`. It is not a scientific qualification service, scheduler, training workflow or promotion path.

The next reasoning task is to assess **new admissible measured evidence**, if any is supplied. If no new source and independent receipts exist, the correct decision is **no scientific state change**. Do not relabel the preparation registry, synthetic spatial fixture, software test pass or Jira Done status as biological validation.

Do not fabricate observations, create synthetic fallback evidence, contact authors, commission experiments, start training/folding/GPU work, deploy, or make patient/clinical claims without separate explicit authorization and evidence gates.

## Read these files first

From workspace root `C:/Users/radur/Desktop/onkorag`:

1. `src/onkorag/evaluation/spatial_protein_claims.py` — executing read-only adapter and fail-closed checks.
2. `src/onkorag/docs/spatial-protein-claim-registry-spec.md` — record schema, claims and provenance contract.
3. `src/onkorag/docs/spatial-protein-acceptance-report.md` — observed test totals, real-source result and blocker ledger.
4. `src/onkorag/docs/spatial-protein-uncertainty-contract.md` and `spatial-protein-evaluation-protocol.md` — support masks, uncertainty and measured evaluation requirements.
5. `src/onkorag/docs/protein-tissue-q2-acquisition-decision.md` — Q2 evidence and rights decisions.
6. `src/onkorag/docs/protein-tissue-q3-protocol.md`, `protein-tissue-validation-protocol.md`, `spatial-mri-observation-spec.md` and `spatial-teacher-ablation-protocol.md` — prospective scientific gates; not completed experiments.
7. `tests/test_spatial_protein_claim_registry.py` — 17 focused acceptance tests in the outer repository.

The separately modified `docs/protein-tissue-q2-measurement-implementation-handoff.md` and untracked progress/class-reference/data-flow files are unrelated working-tree content. Do not overwrite, stage or publish them as part of this registry work.

## Verified source identities

| Source | Identity |
|---|---|
| Q2 preparation report | `experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/6d27e03916894fae1a3141b3/q2-preparation-report.json` |
| Q2 report SHA-256 | `688af7113bc69dd552610567b2dbf0073471dc53249e51a9ff202829836169f4` |
| Q2 configuration SHA-256 | `6d27e03916894fae1a3141b36fc80a9e09da0efca42907d4857e1f76028fd7a1` |
| Spatial fixture | `experiments/ispy1-spatial-mri/ISPY1_1002/manifest.json` |
| Spatial manifest SHA-256 | `75b6d6c524ff483b9353d7fdf3700800571adf66378c807aeae91d9ca7dcb9c8` |
| Spatial artifact ID | `ispy1-synthetic-st-ispy1_1002-v1` |

Required spatial origins are:

```text
mri=measured
tumour_mask=expert_annotation
reference_prior=reference_transfer
spatial_transcriptomics=synthetic
```

The spatial fixture has 1,196 synthetic spots, zero observed transcriptomes, no raw allele-capable reads and `allele_readout=not_simulated`. Measured MRI and expert tumour annotation do not make its transcriptomics observed or patient-specific ground truth. Q2 origins remain `publication_metadata=reference_transfer` and `primary_observations=unavailable`.

## Registry receipt and claim boundary

The real-source smoke verification on 14 December returned:

```text
result=verified_preparation_claims_blocked
registry_id=preparation-ba25cec92c5e96d3
registry_sha256=117e46680552e388db9cbe276579d170821ccb416cf1607df4ec7a1c28e424e5
claims=9
statuses=[blocked]
clinical_release=false
```

This is a preparation assessment identity, not an evidence receipt or clinical authorization. Its recorded `implementation_commit` is the then-current package baseline `8b1c7c512da59343b9462b8176a402beb56a7141`; later Git commits version the same adapter content but do not retroactively rewrite that assessment. A changed adapter, source, configuration, rights assertion or claim contract requires a new assessment rather than reuse of this hash.

The nine blocked claims are:

1. `q2_relative_phosphorylation_measurement`
2. `q3_net_growth_rate`
3. `q3_separate_birth_death_rates`
4. `spatial_registered_gene_expression`
5. `spatial_registered_rna_alt_fraction`
6. `spatial_inferred_clone_fraction`
7. `conditional_spatial_prediction`
8. `mri_genotype_spatial_prediction`
9. `teacher_incremental_value`

The adapter exposes `build_preparation_registry_from_files`, `verify_preparation_registry`, `validate_patient_evaluation_design` and `adapter_sha256`. Verification rejects forged/re-sealed promotion, stale source/adapter/configuration dependencies, output identity drift, dropped or altered origins, fabricated measured support, duplicate JSON keys, cross-patient leakage and prohibited target conditioning. A valid split design never implies a biological pass.

## Observed software verification

| Check | Newly observed result |
|---|---:|
| Focused registry suite | **17 passed** |
| Combined spatial contract/inference/workflow/readiness/registry suite | **78 passed**, including the 17 focused tests |
| Q2 phosphorylation regressions | **40 passed** |
| Legacy readiness/acquisition tests | **14 passed** |

The focused suite was rerun after the README merge on 15 December: **17 passed**. The previously recorded 23 bridge tests were not rerun for this registry task and must not be added to these totals.

Run the focused suite from the workspace root:

```bash
./.venv/Scripts/python.exe -m pytest tests/test_spatial_protein_claim_registry.py -q -p no:cacheprovider --basetemp=.tmp/pytest-reasoning-handoff-claims
```

No raw observations, populated measurement summaries, trained models, folds, generated evidence or clinical releases were created by this work.

## Repository and publishing state

There are two distinct Git histories:

- Package repository `C:/Users/radur/Desktop/onkorag/src/onkorag`: adapter commit `8ab15a1`, README rename `49b0cfa`, and merged/pushed `main` at `d9408f1`. The canonical documentation file is `README.md`, not `README.md.txt`.
- Outer repository `C:/Users/radur/Desktop/onkorag`: focused tests and ignore rule at `fcdb0e2`, published on remote branch `outer-claim-registry` in `Radu1997/talos-medical`.

The outer history is unrelated to package `main`. It was deliberately published as `outer-claim-registry` instead of merging or overwriting package `main`. Do not force-push either history. This handoff is a new package document; check its Git status before assuming it has been committed or pushed.

## Jira state

Only the **local Jira mirror** was updated. Jira Cloud was not changed. The configured Atlassian settings lack `base_url` and `email`; the updater stops before network authentication. The local ledger reports `unconfigured` because `JIRA_BASE_URL`, `JIRA_EMAIL` and `JIRA_API_TOKEN` are not set in its environment.

Updated local files:

- `jira/backlog.json`: 10 goals and 58 subgoals.
- `jira/talos-jira-import.csv`: 68 generated rows.
- `jira/talos-jira-seed.json`: 20 task definitions.
- `jira/TALOS-BOARD.md`: current local board and authentication blocker.
- `jira/scrum-ledger.json` and `jira/implementation-plan.md`: regenerated local state/plan.

The new `spatial-protein-evidence` goal remains `in-development` and contains:

| Task | Local status | Meaning |
|---|---|---|
| Implement read-only spatial/protein claim registry | Done / ready-for-shipment | Software implementation only |
| Verify registry and Q2/spatial regression gates | Done / ready-for-shipment | Software/source verification only |
| Acquire admissible Q2 and matched spatial evidence | Planning / blocked | Primary measured evidence and rights absent |
| Assess future measured spatial/protein claims | Planning / blocked | No new measured assessment has run |

`scripts/setup_talos_jira.py` had an unmatched parenthesis repaired and now derives stable IDs for legacy seed rows. `scripts/enrich_jira_backlog.py` contains the new goal/task descriptions. Offline plan generation and Python compilation succeeded. These Jira files/scripts are local ignored workspace content, not proof of Jira Cloud publication or GitHub commits.

To synchronize Jira Cloud later, first supply the exact HTTPS base URL, account email and permitted API token, then perform a dry run against an existing project. Only an explicit apply request may update remote issues. Do not create a missing project without separate authorization.

## Next reasoning gates

1. **Q2:** review only a newly supplied immutable acquisition with primary pY1248/total-HER2 observations, declared material/context, quantitative QC, repeatability and operation-specific rights. Publication metadata cannot unlock Q2 or downstream fitting.
2. **Spatial truth:** pin and review a measured release with specimen/donor identity, assay content, allele-capable molecules where required, physical geometry and independently checked registration. Do not use the current synthetic fixture as a measured development or holdout cohort.
3. **Q3/tissue/MRI:** require linked longitudinal counts and tissue/DCE observables under the frozen protocols. Separate birth/death claims additionally need independent death evidence. Do not fit current synthetic scenarios as if they were real measurements.
4. **Prediction/teacher:** require measured held-out regions or donors, established genotype where used, frozen identical-input baselines, teacher-output rights and independent external evaluation. Keep target ST out of MRI-only inference.
5. **Claim governance:** bind any future result to a new source/configuration/claim version and independent receipts. Preserve unavailable masks and component origins; no Q2, Q3 or component-only receipt can promote patient MRI or clinical claims.

A useful reasoning response should identify the exact new evidence and receipt, the single claim/version it supports, the gates independently satisfied, and every remaining blocker. If none is supplied, retain all nine blocked claims unchanged.
