# Spatial/molecular measured-evaluation protocol

Protocol-only deliverable for the P2 research work package in the [molecular bridge handoff](spatial-careplan-molecular-bridge-handoff.md). Version 1, 15 December 2026.

**Execution is not authorized by this document.** No eligible measured development/evaluation cohort, independent registration, complete operation rights, or calibrated clinical endpoint is currently established. All nine scientific claims remain blocked. This protocol does not modify the CarePlan workflow or authorize training, provider calls, dataset downloads, or clinical use.

## 1. Prospective execution gates

Freeze a signed execution amendment only after all applicable gates are satisfied:

1. Publisher/source declarations establish exact assay processing units and normalization.
2. Independent histology landmarks, source spot selection, physical support, and any required MRI/specimen registration are verified.
3. Patient, donor, specimen, section, region, collection time, result-availability time, intervention time, and decision cutoff are resolved by evidence-backed joins.
4. Every source and derived artifact has explicit processing, comparator, evaluation, and—if requested—training permission. Restricted ancestors remain restricted under renaming or embedding.
5. Donor/batch split assignments, external-validation units, target conditioning, preprocessing provenance, and negative controls are frozen before outcomes are inspected.
6. Each molecular teacher has separately typed, content-verified receipts. No teacher output is relabeled as a patient measurement.

SPA119 may remain a component reference during protocol review. It is not an eligible measured development or evaluation cohort under the current evidence.

## 2. Frozen endpoint and estimands

The first proposed measured endpoint is **gene-specific spatial expression per observed capture spot in the publisher-declared assay unit**, on an explicitly registered physical support. Record the ordered gene axis, native and effective resolution, spot/cell-mixture support, processing provenance, unavailable regions, and biological sample count.

Do not call the endpoint raw UMI counts, normalized expression, RNA alternate fraction, clone fraction, single-cell expression, protein activity, or treatment response unless separately established. Integer storage alone does not define units. Unknown units and normalization block quantitative execution rather than permitting an assumed transform.

Primary estimands, frozen before model selection:

- Per-gene error between held-out measured and predicted expression in the declared analysis scale, aggregated with explicit gene and spot denominators.
- Per-gene rank correlation where defined, with constant-vector and insufficient-support results reported as unavailable rather than zero.
- Region-level coverage: the fraction of eligible measured regions with a finite prediction and a calibrated interval. Unsupported regions remain outside the denominator only by a prespecified support mask, never by post-hoc removal of errors.

Secondary estimands may include spatially aggregated error and interval coverage only after the aggregation scale and mixture model are declared. Averaging log-expression is not a default physical mixture model.

## 3. Donor, batch, and external splits

- Assign all sections, patches, repeated assays, and derived representations from one source donor to one split. For Patient H, SPA119/H3, SPA120/H2, SPA121/H1, derived patches, and shared controls stay together.
- Link duplicate releases and shared assay controls through explicit duplicate pairs; donor identity and duplicate groups form one leakage-blocking unit.
- Keep acquisition site, preservation batch, assay chemistry, decoder/control batch, and imaging batch available as grouping and domain-shift variables. If batch and donor are confounded, report the limitation rather than claiming independent replication.
- Fit all preprocessing, feature selection, gene mapping, imputation, calibration, and model selection on training donors only.
- Keep an external cohort or acquisition domain wholly untouched until the final evaluation. Do not use favorable external results to select modalities, teachers, checkpoints, or transforms.
- For MRI-plus-genotype inference, held-out target RNA/spatial assays and target-derived learned context are forbidden inputs. Assay-assisted inference requires a separately named evaluation mode.

## 4. Frozen comparison arms

Run identical eligible examples and support masks for every arm:

1. **Baseline:** prespecified non-spatial, predecision clinical/acquisition context without molecular teacher outputs.
2. **Spatial-only:** eligible measured spatial summaries without Boltz, AlphaGenome, or CellGemma features.
3. **Baseline + Boltz:** only sequence/context-verified structural features with separately reported confidence and missingness.
4. **Baseline + AlphaGenome:** only permitted, support-matched regulatory features; unsigned scores remain unsigned.
5. **Baseline + CellGemma:** only decoder/context-verified perturbation features with exact chemical and control definitions.
6. **Combined eligible teachers:** evaluated only if every individual arm and permission gate passes; no multiplication of teacher confidence scores.

Any spatial-only treatment-set or CarePlan feature experiment is a separate later protocol. It requires new outcome definitions, treatment-set calibration, claim-filter recalibration, and measured clinical utility. Shadow research accuracy alone cannot change therapy eligibility or ranking.

## 5. Negative controls and required comparators

Include all applicable controls on the same examples:

- No-change/control-expression prediction.
- The decoder-specific mean-shift baseline, kept distinct from residual and final expression.
- A simple context-only model fitted on training donors.
- Identity/ref-versus-ref track comparison where relevant; identical sequence and context must not create a nonzero effect through preprocessing.
- A training-only donor/label permutation diagnostic, with its result labeled as a negative control rather than biological evidence.
- Unavailable and out-of-support controls, which must remain null and must not be converted to zero-error or zero-expression observations.

A teacher arm that cannot beat no-change, mean-shift, or simple context is reported as no demonstrated incremental value. Generation variability is not biological uncertainty.

## 6. Domain shift, uncertainty, and calibration

Report performance and unavailable coverage by donor, site, preservation, assay chemistry, imaging batch, gene support, physical resolution, and specimen context. Do not pool away a failed acquisition domain.

Preserve registration, sampling, spot/cell-mixture, assay, model-discrepancy, and teacher uncertainty as separate sources with dependencies. Fit prediction intervals on a donor-disjoint calibration partition and evaluate coverage on untouched donors. Report interval target, kind, level, calibration domain, biological sample count, and coverage denominator.

Any change to molecular features, ordered gene axis, normalization, decoder, teacher, context, permissions, or eligible cohort invalidates reuse of previous calibration claims. Refit and recalibrate both the prediction model and any downstream claim filter under a new frozen amendment.

## 7. Final evaluation and stopping rules

- Evaluate the frozen test/external partitions once after all development decisions are complete.
- Publish all arms, negative controls, unavailable coverage, failed domains, and denominators, including unfavorable results.
- Do not select the best modality or teacher based on favorable held-out outcomes and then report the same partition as confirmatory.
- Stop on donor/control leakage, target conditioning, missing permission, unsupported unit conversion, unresolved case linkage, or a changed input/config/model hash.
- A software receipt pass is not a biological pass. No result becomes a measured FHIR Observation or treatment recommendation through this protocol.

## 8. Current disposition

Execution remains **blocked**. The next scientific decision is whether new admissible evidence supports one named claim, beginning with explicit units/normalization and independent registration. Until then, the valid outcome is no scientific state change. The completed shadow-mode engineering and PC-01–PC-20 tests do not alter this disposition.
