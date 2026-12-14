# Reasoning-model handoff: ERBB2 Q2 measurement qualification

Prepared 14 December 2026 for reasoning and supervision of the next Q2 decision.

## Current state

**Software prepared; real Q2 qualification remains blocked.** The measurement contract, observation-level calculations, uncertainty handling, offline workflow, and focused tests are implemented. No real observations were manufactured, no readiness flag was promoted, and no activity or cell-rate fit was performed.

The next reasoning task is to supervise acquisition and interpretation of admissible real evidence, not to make the existing package appear qualified. Do not fabricate observations, promote readiness, contact authors, commission experiments, fit/train/fold, use GPUs, deploy, or make patient or clinical claims. External contact, new experiments, and downstream scientific or engineering work require separate authorization and evidence gates.

## Read these files

From the workspace root `C:/Users/radur/Desktop/onkorag`:

1. `src/onkorag/docs/protein-tissue-q2-measurement-implementation.md` — implementation, observed results, and real-package state.
2. `src/onkorag/docs/protein-tissue-q2-profile-migration.md` — purpose-profile semantics and measurement definitions.
3. `src/onkorag/docs/protein-tissue-q2-measurement-implementation-handoff.md` — original scope, acceptance coverage, and scientific rationale.
4. `experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/6d27e03916894fae1a3141b3/q2-preparation-report.md` — current generated preparation result.
5. `experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/q2-evidence-request.md` — unsent draft; reading it does not authorize sending it.

## Stage boundaries that must remain explicit

- `q2_molecular_measurement_v2` supports a fixed 48-hour molecular endpoint without Q3 viable-count or sister-well requirements.
- `q3_molecular_cellular_linkage_v2` adds longitudinal molecular/count linkage and qualified counts. Separate death evidence is needed only for separate proliferation/death claims, not automatically for an identifiable net-growth claim.
- Storage/processing permission is independent of derivative-training permission. Unknown training rights keep fitting eligibility false; article availability does not imply either permission.
- Traceable measurement of declared material is distinct from exact full-sequence or structural attribution. Neither may be inferred from the other.
- Synthetic fixtures test arithmetic and fail-closed behavior only. They cannot qualify real data, establish biological repeatability, or support molecular effects.
- Passing Q2 measurement QC cannot unlock cell-rate fitting, M1 promotion, patient transfer, or clinical release.

## Legacy behavior preserved

The legacy v1 implementation and its six blockers remain unchanged:

```text
completed_acquisition_receipt_missing
intended_use_rights_unresolved
exact_clone_identity_unresolved
preferred_context_not_exact
raw_molecular_replicates_unavailable
sister_well_linkage_unresolved
```

Do not relabel this historical result as a pass or weaken it through the new Q2 profile. Purpose-specific Q2 acquisition blockers are reported separately.

## Active preparation output

Configuration SHA-256:

```text
6d27e03916894fae1a3141b36fc80a9e09da0efca42907d4857e1f76028fd7a1
```

Active report directory:

```text
experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/6d27e03916894fae1a3141b3/
```

It contains only:

```text
q2-preparation-report.json
q2-preparation-report.md
```

The earlier `experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/0ac7ec99788f8025ed6acd28/` directory is a superseded draft and must not be used. Its cleanup was not completed because removal approval expired; do not treat it as active evidence or delete it without fresh authorization.

Verification found 48 Q0/Q1 files and 78 historical dependency files unchanged. No real observation or populated measurement-summary files were created. The historical Q0/Q1 result was not rerun or recycled as a Q2 qualification.

Generated Q2 reports are intentionally ignored and uncommitted. Do not force-add them, raw evidence, or other ignored artifacts to Git.

## Evidence still required for real Q2 qualification

A future real acquisition must provide, with explicit provenance and permitted use:

1. Permitted native images, unedited densitometry, reproducible ROI/acquisition settings, reviewer records, and immutable source hashes.
2. Declared target/control material and context with identity evidence; incomplete attribution must remain an explicit limitation.
3. Independent biological cultures/batches with nested technical observations and actual molecular harvest times.
4. Reciprocal same-lysate or validated aliquot/reprobing pY1248/total-HER2 pairing, predefined matched controls, and loading-control lineage.
5. Calibration/common-response evidence, linearity, saturation/censoring, LOD/LOQ, background definitions, and quantitative QC.
6. Frozen normalization, control, uncertainty, and repeatability rules appropriate to the intended claim.

Publication figures, digitized values, summary mean/SEM, and synthetic data do not substitute for primary observations. A technically valid ratio is not absolute phosphorylation occupancy, a mutant-specific effect, or evidence of clinical benefit.

## Observed software verification

These tests were run from `C:/Users/radur/Desktop/onkorag` with `./.venv/Scripts/python.exe`:

```bash
./.venv/Scripts/python.exe -m pytest tests/test_phosphorylation_contract.py tests/test_phosphorylation_measurement.py tests/test_qualify_erbb2_phosphorylation.py -q -p no:cacheprovider
# 40 passed in 12.95s

./.venv/Scripts/python.exe -m unittest discover -s experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1 -p "test_*.py" -v
# Ran 14 tests in 0.474s — OK

./.venv/Scripts/python.exe -m pytest tests/test_protein_function_evidence.py tests/test_protein_tissue_bridge.py tests/test_protein_tissue_uncertainty.py tests/test_protein_tissue_view.py -q -p no:cacheprovider
# 23 passed in 19.81s
```

Final artifact verification returned:

```text
verified_software_prepared_real_data_blocked
```

These are newly observed software results, not scientific qualification.

## Repository boundary and next reasoning decision

There are two repositories:

- `C:/Users/radur/Desktop/onkorag/src/onkorag`: package modules and documentation.
- `C:/Users/radur/Desktop/onkorag`: allowlisted focused tests and `.gitignore` changes.

The Q2 software preparation is complete. The next reasoning decision is whether a proposed real acquisition satisfies the molecular-only Q2 evidence and rights contract, while retaining Q3 and downstream gates. Until such a release exists, keep real-data readiness blocked, `eligible_for_activity_fit=false`, `eligible_for_cell_rate_fit=false`, `patient_genotype_verified=false`, `ISPY1_transfer=prohibited`, and `clinical_release=false`.
