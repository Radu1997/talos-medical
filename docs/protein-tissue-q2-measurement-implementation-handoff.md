# Q2 implementation handoff: ERBB2 phosphorylation measurement qualification

Prepared 14 December 2026 after reviewing `experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1`. Planning only: no Q2 observations were extracted, no fit/training/fold was run, no authors were contacted, and existing evidence/receipts were not modified.

Read the [M2 qualification plan](protein-tissue-m2-assay-qualification-plan.md), [Q0/Q1 report](../../../experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/qualification-report.md), [acquisition specification](../../../experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/acquisition-specification.md), and [readiness report](../../../experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/q2-readiness-report.md).

## 1. Decision and next deliverable

**Proceed with Q2 software preparation and measurement-contract implementation. Real-data Q2 qualification remains blocked until a suitable acquisition release exists.** The next implementation should produce a read-only, content-validating phosphorylation pipeline, deterministic numerical fixtures, and a truthful blocked result for the current package. It must not produce an artificial observation dataset to make the pipeline look complete.

Q2 asks: can these particular pHER2(Y1248) and total-HER2 measurements support a reproducible relative phosphorylation endpoint, with appropriate normalization and uncertainty, for the declared material and context?

It does not ask whether a protein fold predicts the endpoint, whether phosphorylation causes proliferation, or whether the result applies to I-SPY1 tissue. Those are later gates.

The smallest useful target is **untreated endogenous heterozygous ERBB2 V777L MCF-10A and matched targeted-WT controls at 0.2 ng/mL EGF, with a source-compatible 48-hour molecular harvest**. Retain parental MCF-10A separately. Do not mix in 20 ng/mL or EGF-free arms, MCF7, overexpression, PIK3CA double knock-ins, treated conditions, or different assay endpoints.

## 2. What the inspected artifacts establish

Snapshot: nested package Git HEAD `c7a1fe7`; outer artifact Git HEAD `5a68366`. Both were clean at inspection. There are now **two Git repositories**: the outer workspace versions allowlisted metadata/code; `src/onkorag` versions package code/docs. Earlier descriptions of an unversioned outer workspace are obsolete. See [artifact versioning](../../../artifact-versioning.md).

| Finding | Consequence |
|---|---|
| Saved Q0/Q1 validation summary reports 93/93 integrity checks, 12 frozen sources and 27 context records | Provenance/integrity progress, not 27 independent biological replicates or qualified measurements; not rerun here |
| Saved readiness is `blocked`, `ready_for_q2=false`, with six blockers | No current qualifying acquisition receipt, rights, complete identity/context, molecular observations or linkage |
| Saved validator/preflight tests report 10 and 4 passes | Software branches exist; raw observation contents were not parsed; historical test results only |
| Candidate reference is NP_004439.2, 1,255 residues, with N427/I767/V777/Y1248 | Use this sequence reference, not the first cached fold as WT |
| Cached `36d5340d6c4e2c12896d9bf7` matches declared reference-plus-V777L reconstruction | Earlier apparent K427N discrepancy is resolved relative to the reference; this is still not proof of the complete assayed clone sequence |
| Cached `0bab4e98f16890d9d7e56494` carries N427K relative to that reference | Do not use it as canonical WT; origin of that residue remains unknown |
| Antibody identities are inventoried, including pY1248 Millipore 06-229 and total HER2 CST 2242 | Catalog identification does not establish linearity, exposure, lot, lane pairing or repeatability |
| Published blots/summary counts exist; raw numerator/denominator and biological replicate hierarchy do not | No new numeric phosphorylation endpoint can be claimed from this package |

The exact six readiness codes are `completed_acquisition_receipt_missing`, `intended_use_rights_unresolved`, `exact_clone_identity_unresolved`, `preferred_context_not_exact`, `raw_molecular_replicates_unavailable`, and `sister_well_linkage_unresolved`. Preserve their historical result; do not edit the report into a pass.

The public-search receipt did not find a qualifying raw package. That is not proof none exists. The existing [evidence-request draft](../../../experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/q2-evidence-request.md) is a practical acquisition route, but has not been sent. This planning task does not send it or initiate wet-lab work.

## 3. Correct the stage boundary explicitly, with a new contract version

Code inspection found a material scope mismatch. `q2_readiness_preflight.py::Q2_REQUIRED_GATES` requires `replicate_linkage`. In `validate_acquisition_receipt.py::derive_linkage`, that gate requires at least three batches, at least four post-baseline times, viable-count wells and molecular/cellular sister-well groups. The acquisition specification itself says a single 48-hour molecular measurement may support activity-only review. Requiring Q3 longitudinal evidence for all Q2 reviews prevents that intended branch.

Do not silently remove checks from v1 or relabel its current failure. Implement **versioned, purpose-specific profiles**, retain v1 behavior/tests, and publish the rationale in a migration note:

| Profile | Necessary linkage and evidence | Not required for this profile |
|---|---|---|
| `q2_molecular_measurement_v2` | Source/use provenance; declared material identity/context; independent biological cultures and nested technical observations; pY1248/total HER2 from the same lysate or a validated aliquot/reprobing relationship; matched controls; actual molecular time; quantitative measurement QC | Longitudinal viable counts, count-well sister groups, apoptosis trajectories, or a WT structural model |
| `q3_molecular_cellular_linkage_v2` | All applicable Q2 requirements plus time-resolved molecular/count linkage and a qualified count process | Death readout only if the claim is limited to identifiable net growth |
| Existing v1 combined acquisition contract | Preserve existing semantics and historical outcomes | No retroactive reinterpretation |

Q2 still requires enough biological replication to assess the intended repeatability claim. Three independent paired batches is a useful prospective starting design, not an automatic universal sufficiency threshold. Record actual batches/clones and uncertainty. One blot or technical repeats of one culture may support traceable descriptive QC but cannot establish biological repeatability. Do not require four time points to estimate a fixed 48-hour endpoint.

Use the same purpose-specific approach to rights. Current v1 demands storage, processing and derivative-model/training permission before Q2 readiness. A new measurement-only profile should record each permission separately: documented permission for storage/processing enables only those operations; unknown training rights keep `eligible_for_activity_fit=false`. No permission is inferred from article availability or from this handoff. Preserve the stricter v1 outcome. Any future fitting operation must independently satisfy its rights gate.

Likewise, distinguish **traceable measurement of identified material** from **exact sequence attribution**. An incompletely sequenced clone can have valid quantitative bands, but its result cannot establish an exact V777L-only effect or exact structure reuse. Record these as separate claim gates. Unknown or contradictory clone identity blocks the target comparison; incomplete full-sequence attribution remains an explicit limitation, not a fictional sequence hash. Do not demand proof of every genome-wide allele merely to calculate technical blot QC, and do not call technical QC complete Q1 qualification.

## 4. Measurement endpoint and scientific basis

[Zabransky et al., PNAS 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4653184/) supports keeping signaling, migration, growth and genetic context distinct. Q2 should therefore name the endpoint `relative_pHER2_Y1248_over_total_HER2`, not generic activity, catalytic rate, mutant-protein amount or cell growth.

Quantitative immunoblotting requires validated detection ranges and normalization. [The Design of a Quantitative Western Blot Experiment (2014)](https://onlinelibrary.wiley.com/doi/10.1155/2014/361590) supports validating antibodies and the linear range for each target. [Misleading Westerns (2019)](https://onlinelibrary.wiley.com/doi/10.1155/2019/5214821) explains why apparently linear but nonproportional signals can still invalidate simple ratios. Use these as measurement-method references, not as evidence that the present blots are quantitative.

[Evaluating Strategies to Normalise Biological Replicates of Western Blot Data (2014)](https://pmc.ncbi.nlm.nih.gov/articles/PMC3903630/) shows that normalization changes uncertainty. [A critical path to reproducible quantitative western blots (2022)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9585080/) motivates target-specific dynamic-range checks and interblot controls. These support the explicit numerator/denominator, calibration-group and shared-control requirements below.

### Define the estimand before inspecting target effects

For a qualified lysate/lane, let `P` and `H` be background-corrected, detector-calibrated relative pY1248 and total-HER2 signals. If signal scales/exposure differences are compatible under a validated calibration, define:

```text
r_i = P_i / H_i
z_i = log(P_i) - log(H_i)                 [positive, quantifiable signals only]
delta_i = z_i - z_reference_group(i)     [matched control rule fixed in advance]
fold_change_i = exp(delta_i)
```

Use natural logarithms explicitly, or declare another base with exact conversion. Store both original signals and derived quantities. Do not select whichever targeted-WT clone makes the effect larger. WT1/WT2/WT3 remain distinct; prespecify whether controls are matched individually or combined with a stated model. The geometric-mean log contrast above is not interchangeable with a ratio of pooled arithmetic means.

This assay-relative ratio need not lie in [0,1]. It is **not absolute Y1248 site occupancy**: different antibodies, epitopes, response curves and detector gains prevent that interpretation without additional calibration. In a heterozygous knock-in, bulk phospho and total signals generally include both allelic products and cellular mixtures. Do not claim V777L-specific phosphorylation or divide by two to infer it.

For same-sample loading normalization, `(P/L)/(H/L)=P/H` algebraically when exactly the same `L` and correction are used. Do not divide by the loading control twice or pretend the reused factor creates independent measurements. Retain loading control for sample/transfer/QC and any explicitly justified normalization. Total HER2 is a biological abundance variable as well as a denominator; retain its separate behavior rather than normalizing away all biology.

### Censoring and background

- Negative background-corrected signals are not negative abundance: flag measurement/background failure or below-quantification status, preserving raw values.
- A zero, negative or insufficiently quantified denominator gives no valid simple ratio. Never add an arbitrary epsilon to make it finite.
- Saturation is censoring, not a large accurate value. Use a prespecified valid exposure or a calibrated censored measurement model; otherwise mark unquantifiable.
- Multiple exposures/ROIs from one lane are technical views, not independent samples. Pick exposures by a blinded rule using QC, not effect direction.
- Non-detection is not evidence that phosphorylation is exactly zero. A detection bound can be retained only if its calibration is available.
- If pHER2 and total HER2 came from different blots/exposures, require a validated common-reference/response relation. Same cell-line name alone does not establish a paired lysate.

## 5. Implement the content validator that is currently missing

The acquisition receipt validator checks metadata and file integrity. Its preflight explicitly does not parse observation contents. Keep that separation, then add an observation-level qualification stage that verifies the declared claims against actual rows and available evidence.

### Input release

Use a new immutable acquisition release. It must contain a completed receipt, artifact hashes, scoped permissions, clone/context records, raw images and acquisition metadata, lane/lysate/aliquot maps, unedited densitometry, ROI/background definitions, exposure/linearity evidence, control mapping and biological/technical replicate hierarchy. A publication screenshot, digitized figure, summary mean/SEM or manufactured CSV cannot satisfy the primary-data contract. Do not repeat downloads of already frozen publication sources merely to appear to advance Q2.

Support a narrow, documented initial import format—e.g. UTF-8 CSV and JSON with required fields—rather than a universal image-analysis pipeline. Accept supplied quantitative ROI output only when it links to traceable native image evidence and reproducible settings. Independent remeasurement can be an explicit review step; do not equate opening an image with validating its densitometry.

### Required observation fields

```text
schema_version, observation_id, source_file_id, source_sha256, source_row_id
release_id, rights_receipt_id, use_profile
cell_context_id, clone_id, clone_role, identity_evidence_ids
biological_batch_id, independent_culture_id, biological_replicate_id
technical_replicate_id, lysate_id, aliquot_id, plate_id, well_id
time_hours, time_zero_definition, egf_value, egf_unit, treatment_status
image_id, blot_id, membrane_id, lane_id, exposure_id, roi_id
analyte, antibody_id, catalog, lot_status, lot_value, phosphosite
raw_integrated_signal, background_value, background_formula, roi_area
corrected_signal, intensity_units, detector_calibration_id
linearity_status, saturation_status, lod/loq_evidence_id
paired_lysate_analyte_ids, loading_control_id, normalization_group_id
control_observation_ids, inclusion_status, exclusion_reason, reviewer_receipt
origin, processed_from, clinical_release=false
```

Specify whether background is per-pixel or integrated: for area `A`, `signal_corrected=signal_integrated-A*background_per_pixel` differs from subtracting an already integrated background. Store formulas and units; independently recompute corrected values and compare with declared outputs within a frozen rounding tolerance.

Join every numerator to its denominator explicitly, not by CSV row order. Recompute distinct biological culture/batch counts and analyte coverage from rows; do not trust declared counts/booleans alone. Reject duplicate IDs, orphan controls, cross-clone/time/condition pairs, unknown source hashes, and reuse of a single raw observation under several names. Preserve exclusion reasons without deleting failed rows from the audit trail.

If the schema includes an antibody lot that was not reported, keep it unknown. The existing strict profile may reject it; any new profile must state which QC claim is consequently unsupported and what independent reagent-specific evidence is necessary. A missing lot cannot be silently replaced by the publication catalog number. Do not weaken quantitative linearity or source identity to admit historical summary figures.

## 6. Uncertainty and Q2/Q4 separation

Start with direct, traceable measurement calculations and repeatability summaries; do not fit a genotype-to-function predictor during Q2. A future measurement-error model may be justified, but it must be separate from learning molecular effects.

For positive quantifiable signals, the first-order variance identity

```text
Var(log P - log H) ≈ Var(P)/E(P)^2 + Var(H)/E(H)^2
                    - 2*Cov(P,H)/(E(P)*E(H))
```

is a diagnostic approximation, not the default near detection limits. Obtain variance/covariance from justified technical observations or a calibrated measurement model; do not invent independence or convert an undocumented SEM into a per-lane SD. For shared reference normalization, multiple `delta_i` values share reference error. Joint sampling/resampling must retain that covariance.

Bootstrap, if appropriate, at the independent culture/batch level with nested technical observations and control pairing intact. With too few biological units, report technical repeatability/descriptive ranges and `biological_precision_not_established`; thousands of resamples do not create independent cultures. Distinguish variability between targeted-WT clones from technical noise.

Every uncertainty artifact needs `interval_target`, `interval_kind`, level, sampling/model assumptions, biological and technical sample counts, control-group identity, and a small-sample warning/status. A technical interval around a ratio, a confidence interval for a context-specific contrast, and a predictive interval for a future biological replicate have different meanings. There is no requirement that an effect be positive or statistically significant to qualify a measurement.

Freeze QC/normalization rules before reviewing mutation-control effect estimates. Q2 can report instrument validity and data availability for the full release; it must not tune thresholds/model choices on future test outcomes. If held-out molecular prediction is planned, mask target contrast summaries until Q4 partitions are frozen, or record that the outcomes have already been inspected and reserve a fresh evaluation set. Shared control-normalization groups belong in the future leakage graph.

SBC is not necessary for deterministic ratio qualification. If a Bayesian measurement model is later introduced, use simulated known truth to check its inference, with independent assay evidence still required for biological validity. No claim of calibrated functional prediction follows from a successful arithmetic test.

## 7. Implementation work packages

### A — Versioned stage profiles and state machine

Implement explicit `q2_molecular_measurement_v2` and `q3_molecular_cellular_linkage_v2` dispatch. Keep legacy receipt validation/preflight unchanged for v1. Reject unknown schema/profile combinations. Add migration tests demonstrating that the same incomplete historical package still fails real-data readiness; molecular-only fixtures may pass the new software branch without making the real package qualified.

Use separate states: `software_prepared`, `acquisition_candidate`, `measurement_parse_rejected`, `measurement_qc_failed`, `measurement_qc_passed`, `biological_repeatability_not_established`, and `measurement_qualified_for_declared_context`. Record identity attribution, rights and future fitting eligibility as separate fields. Passing Q2 alone must never emit `assay_calibrated_component` or `qualified_activity_and_cell_rate_component`.

### B — Observation parser and evidence joins

Implement the narrow content parser, explicit pairing, source/hash verification, correction/normalization formulas and row-level QC. Prefer existing `ContractError`, hashing and sealing utilities. Source files are read-only; record before/after hashes. Every derived row must be replayable to its raw observation and processing configuration.

### C — Measurement uncertainty and audit report

Produce separate technical and biological summaries where supported, correlated control normalization, censoring/unavailable decisions, duplicate-evidence checks and a concise human-readable report. Include normalized total-HER2 abundance as a separate diagnostic where valid; do not call it a protein concentration.

### D — Release and future handoff

Proposed new package modules:

- `src/onkorag/data/protein_assays/phosphorylation_contract.py`: schema/profiles and row validation.
- `src/onkorag/evaluation/phosphorylation_measurement.py`: measurement QC, normalization and uncertainty.
- `src/onkorag/workflows/qualify_erbb2_phosphorylation.py`: offline CLI, sealed release/report.

These are proposed files, not implementations. Integrate with `integrations/protein_function_evidence.py` only through a measurement receipt that cannot trigger functional-mode promotion. Existing outer validators can delegate to new profile code while preserving the v1 adapter; avoid two divergent copies of the schema.

For a later valid input release, output to `experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/<release-config-hash>/`:

| Artifact | Contents |
|---|---|
| `input-manifest.json` | Receipt/profile, immutable sources, intended-use permissions, code/config hashes |
| `phosphorylation-observations.csv` | Actual parsed per-observation signals/metadata only; never created as fictitious evidence when input is absent |
| `measurement-pairs.csv` | Exact numerator/denominator/control relationships and derived values/status |
| `measurement-qc.json` | Row/blot/lysate decisions, censoring, exclusions, reference evidence |
| `normalization-receipt.json` | Frozen formulas, exposure/response calibration, reference-group rules |
| `measurement-uncertainty.json` | Joint error/replicate summaries with interval semantics and unresolved precision |
| `activity-assay-receipt.json` | Measurement qualification only, no fitted molecular effect or tissue rate |
| `q2-qualification-report.md` | Scope, evidence, failures, eligible next tasks and remaining limitations |

With no new qualifying acquisition, emit only a preparation/blocker report in a new location. Do not create real observation tables, populated scientific summaries or new readiness flags. Preserve Q0/Q1 sources, ledgers and reports byte-for-byte.

## 8. Acceptance tests

Proposed tests live in the outer `tests/` directory. They must be explicitly included in the outer repository allowlist if versioned; do not accidentally add raw images, extracted source text or restricted payloads. New source modules and this handoff belong to the nested repository. No commits are performed by this planning task.

| ID | Fixture / check | Required result |
|---|---|---|
| Q2-01 | Current frozen Q0/Q1 package with no completed acquisition | Still blocked/unqualified; no observations fabricated; input hashes unchanged |
| Q2-02 | Metadata candidate passes, but observation file has invalid/missing analytes | Content qualification fails despite receipt/preflight pass |
| Q2-03 | Valid 48-hour molecular-only fixture without cell counts | v2 molecular branch can pass its scoped software/QC checks; v1/Q3 requirements remain unchanged |
| Q2-04 | Processing permitted but training unresolved | Only explicitly permitted measurement processing may proceed in v2; fitting remains false |
| Q2-05 | Unknown profile/version or contradictory declarations | Fail closed; no fallback to less restrictive profile |
| Q2-06 | Scrambled row order or cross-lysate numerator/denominator | Correct explicit joins or rejection; no positional pairing |
| Q2-07 | EGF ng/mL vs ng/µL, 48 h vs 48 d, treated or double-KI sample | Dimension checks/context rejection; no silent normalization into preferred context |
| Q2-08 | Known per-pixel/integrated background fixtures | Correct area-aware recomputation; double subtraction detected |
| Q2-09 | Denominator zero/negative/below LOQ; saturated numerator | Unquantifiable/censored with reason; no epsilon and no exact zero claim |
| Q2-10 | Different antibody/exposure gains without common calibration | Reject cross-scale ratio/comparison; calibrated fixture recovers expected relative contrast |
| Q2-11 | P/L and H/L use same L | Cancels once algebraically; no duplicated loading normalization/error contribution |
| Q2-12 | Two distinct WT clones and shared reference group | Clone identities retained; predefined normalization honored; no favorable-control selection |
| Q2-13 | Duplicate ROI/exposure/image under new ID | Flag shared evidence; no increase in independent biological n or spurious precision |
| Q2-14 | Known correlated P/H plus shared control errors | Joint uncertainty agrees with independent analytic/Monte Carlo reference within preset tolerance |
| Q2-15 | Many technical views but one biological culture | Technical information may improve; biological replication stays one and repeatability gate stays unresolved |
| Q2-16 | Negative/null target effect with otherwise valid measurements | Measurement QC does not require activation/significance |
| Q2-17 | Ratios above 1; heterozygous target | Valid relative ratios not clipped to [0,1]; no occupancy or mutant-only interpretation |
| Q2-18 | Missing exact fold/context but valid measurement fixture | Measurement status separate from structural attribution; no structure-based fit/patient claim |
| Q2-19 | Published mean/SEM, figure-derived or synthetic data submitted as primary | Reject origin mismatch; synthetic fixtures cannot promote real readiness |
| Q2-20 | Change source, pairing, normalization, permission or profile | Dependency hash changes and stale output invalidates; replay is deterministic |
| Q2-21 | Insufficient batches or no repeatability evidence | Partial/descriptive status; no fabricated confidence from resampling |
| Q2-22 | Q2 receipt presented to cell-rate/M1 promotion path | Refused absent Q3/Q4/model validation; all patient/clinical gates remain false |

Freeze numerical tolerances for arithmetic fixtures separately from biological error budgets. Q2-14 can use a fixed simulated joint distribution and predeclared Monte Carlo uncertainty; it does not demonstrate calibration on actual blots. Existing 10 acquisition-validator and 4 preflight tests should still pass, along with affected protein-function gate tests. Report exact commands and newly observed counts; do not recycle historical pass totals.

## 9. External evidence and the next decision

Two paths can supply real inputs: a traceable archived release from the original laboratory with use permissions and raw measurement/linkage records, or a separately scoped new experiment. An independent experiment is a new study, not recovered Zabransky data. The existing request draft can be narrowed to the molecular-only 48-hour endpoint first; preserve the broader longitudinal request for Q3. Contacting people or commissioning experiments is a separate action and was not performed here.

No additional folding is needed to qualify phosphorylation. No AlphaGenome output, structural confidence score, synthetic RNA, or current tissue scenario fills a missing band measurement. The resolved N427K/V777L reference issue should prevent repeating obsolete sequence objections, while complete biological material identity and exact structure-context attribution remain separate open questions.

After Q2, the next decision is whether the evidence supports: (a) descriptive molecular QC only; (b) a repeatable, context-qualified phosphorylation endpoint eligible for a separately rights-cleared calibration study; or (c) no usable quantitative endpoint. Only then proceed to Q3 linkage/rate identification and Q4 evaluation partitions. A single V777L/control comparison cannot establish general predictive benefit of structures across variants.

The implementation-model completion report must contain changed code/tests, purpose-profile migration results, preserved source hashes, real-vs-synthetic fixture separation, a working blocked path for this package, any actual measurement qualification with its evidence, exact test results, and remaining acquisition requirements. If only software is prepared, say so plainly. Keep `eligible_for_cell_rate_fit=false`, `patient_genotype_verified=false`, `ISPY1_transfer=prohibited`, and `clinical_release=false` throughout Q2.
