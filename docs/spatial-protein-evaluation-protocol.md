# Spatial/protein independent evaluation protocol

Status: proposed integration contract. Reuse `data/spatial_mri/splits.py` and `evaluation/spatial_mri_protocol.py`; do not create a second scheduler or broaden the existing v1 RNA-alt protocol into unrelated assay claims.

## Freeze before fitting or test-label review

1. Claim ID, endpoint/units, population/material context, eligible physical support, inference cutoff and allowed inputs.
2. Source/release identities and hashes, rights scope, assay and registration receipts, implementation/config hashes and known cross-release duplicates.
3. Independent-unit splits, callable-region rules, QC/exclusions, preprocessing, reference-assay model and missingness policy.
4. Baseline/teacher arms, primary metric, interval target/kind/level, abstention policy and minimum useful improvement with sample-size/precision justification.
5. External-acquisition/domain requirements, unsupported claims and stop conditions. Test outcomes cannot choose these settings retrospectively.

## Split and leakage rules

- Patient prediction groups all visits, lesions, sections, patches and explicit duplicate pairs by patient/source donor. No correlated spot/voxel split is an independent-patient evaluation.
- Assay models use independent batch/culture/context/variant splits appropriate to their claim; technical wells/exposures/ROIs stay with their biological unit.
- Fit normalization, imputation and feature selection on training data only. Shared control normalization and preprocessing dependencies belong in the split graph.
- MRI-plus-genotype inference cannot receive target ST/RNA-alt labels through inputs, teacher conditioning, registration or test-informed preprocessing.
- Component-only expression, Q2 and Q3 receipts do not promote registered MRI or clinical claims. Synthetic and different-generator tests are robustness checks, not biological validation.

## Evaluation and decision

Compare all model/teacher arms on identical eligible examples, support and preprocessing. Report independent sample counts, error, primary improvement with clustered uncertainty, interval coverage/width, supported coverage, abstention and out-of-domain rates. All-abstention or unbounded intervals do not pass.

For the existing spatial v1 gate, `registered_measurement` requires identity/rights, software, numerical, independent registration and molecular gates plus non-vacuous support. Learned prediction additionally needs calibration, patient-clustered improvement and external-acquisition evidence. Q2/Q3 claims use their own versioned contracts; no cross-stage universal Boolean is introduced.

`passed` applies only to the named claim after all required evidence is current and independently checked. `failed` records tested unmet criteria; `blocked` records missing evidence/rights; `inconclusive` records inadequate precision or sample size. `not_run` remains distinct. A narrow null result can be a valid measurement result.

## Minimum independent oracles

- Analytic constant-growth and shared-control/shared-transform covariance fixtures, checked independently rather than calling the same function twice.
- Wrong source/rights/config/output identity and forged/stale pass metadata must reject.
- Explicit duplicate-patient/section and target-conditioned teacher examples must reject.
- Zero coverage, no coverage, rejected QC and synthetic labels must survive serialization and UI/export round trips.
- Real measured held-out donors/batches are required for biological claims; simulated fixtures establish numerics only.

If the eligible cohort is too small to estimate a useful effect/interval, report `inconclusive` and preserve the held-out set rather than repeatedly inspecting it to tune the protocol.
