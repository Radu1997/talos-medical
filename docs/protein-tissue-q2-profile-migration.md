# Q2 measurement profile migration and import contract

Implementation contract, 14 December 2026. This note accompanies the [Q2 implementation handoff](protein-tissue-q2-measurement-implementation-handoff.md). It changes software preparation only; it does not change the historical readiness result or qualify the current Zabransky package.

## 1. Why there are new profiles

The legacy `talos.q2.readiness-preflight.v1` adapter combines molecular, longitudinal viable-count, and sister-well requirements. Its `replicate_linkage` gate requires at least three biological batches and four post-baseline times. That behavior and its six current blockers remain unchanged.

The new profiles separate the scientific questions:

| Profile | Measurement scope | Additional requirements |
|---|---|---|
| `q2_molecular_measurement_v2` | Traceable pHER2(Y1248)/total-HER2 measurement in a declared material/context | Independent cultures, nested technical observations, explicit lysate/aliquot pairing, matched controls, molecular time, quantitative QC and operation-specific rights |
| `q3_molecular_cellular_linkage_v2` | Molecular measurement linked to a qualified viable-count process | Time-resolved molecular/count sister groups; death evidence only for separate proliferation/death claims |

A fixed 48-hour molecular endpoint does not need four time points. Q2 does not require viable counts, count-well sister groups, apoptosis trajectories, or a WT structure. Q3 does not turn a net-growth slope into separate birth and death rates without death evidence.

The configured number of batches is a declared prospective starting rule, not a universal biological sufficiency theorem. One culture with any number of exposures or ROIs still has biological sample size one.

Unknown profiles, schema versions, or contradictory profile declarations fail closed. There is no fallback to v1 or to a less restrictive profile.

## 2. Rights and identity are separate gates

`rights_receipts` declares `storage`, `processing`, and `derivative_model_training` independently for explicit `source_file_ids`. Measurement processing requires documented storage and processing permission for every source. Unknown training rights leave `eligible_for_activity_fit=false`; they do not block an otherwise permitted measurement calculation.

Article readability never supplies permission. A future fit needs its own rights, Q4 partition, and evaluation gates even if measurement QC passes.

`identity_status` distinguishes `exact`, `declared`, `incomplete`, `unknown`, and `contradictory`. Quantitative bands can support technical QC without complete full-sequence/structure attribution. Unknown or contradictory material identity blocks target comparison. Incomplete sequence attribution remains an explicit limitation; no sequence hash or exact structural context is invented.

## 3. Narrow release/import format

The initial importer accepts UTF-8 JSON (an array or an object with an `observations` array) and UTF-8 CSV. CSV list fields use semicolons or JSON arrays; `paired_lysate_analyte_ids` is a JSON object. Duplicate JSON keys and CSV columns are rejected. The importer is not a universal image-analysis pipeline.

A release JSON uses:

```text
schema_version = talos.erbb2-phosphorylation.release.v2
release_id, use_profile, execution_purpose, clinical_release=false
expected_context {time_hours, egf_value, egf_unit=ng/mL, treatment_status=untreated}
contexts [...]
source_files [...]
rights_receipts [...]
detector_calibrations [...]
normalization {...}
repeatability {...}
```

`source_files` records immutable relative paths and SHA-256 hashes. Raw densitometry lineage must reach both `native_image` and `densitometry_settings` records. Settings include a nonempty reproducible `settings` object and `reviewer_receipt`. A source declaration or opened image is not independent densitometry validation.

Each observation uses `schema_version=talos.erbb2-phosphorylation.observation.v2` and supplies:

```text
observation_id, source_file_id, source_sha256, source_row_id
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

Optional `quantification_status`, `loq_value`, `loading_control_value`, `loading_normalized_signal`, and `pairing_validation_id` retain censoring and normalization evidence. A missing lot is `lot_status=unknown`, `lot_value=unknown`; the catalog number is not substituted as a lot. Lot-specific QC remains an explicit limitation.

Supported analytes are exactly `pHER2_Y1248` and `total_HER2`, with phosphosite `Y1248` and `not_applicable`, respectively. The pair mapping is reciprocal and explicit. Row order is never used for pairing. Lysate, clone, culture, batch, technical view, time, EGF, treatment, and normalization context must agree. Different aliquots need a validated pairing record.

`execution_purpose=software_fixture` requires both synthetic origins and explicit fixture mode. It can test software arithmetic but never real-data readiness. `real_measurement_qualification` accepts measured origins only; synthetic, figure-derived, and summary mean/SEM records cannot become primary observations.

## 4. Frozen measurement semantics

The endpoint is `relative_pHER2_Y1248_over_total_HER2`.

```text
per-pixel background:  corrected = integrated_signal - roi_area * background_per_pixel
integrated background: corrected = integrated_signal - integrated_background

r_i     = calibrated_P_i / calibrated_H_i
z_i     = ln(calibrated_P_i) - ln(calibrated_H_i)
delta_i = z_i - predefined_reference_group_mean(z)
fold_i  = exp(delta_i)
```

Corrections are recomputed with a frozen numerical tolerance. Double subtraction or duplicated loading normalization is rejected. For one shared loading value, `(P/L)/(H/L)=P/H`; the loading divisor is not applied again or treated as an independent error term.

Different response scales require traceable common-response calibration. Cross-blot/exposure comparisons require validated cross-exposure calibration. Saturation is censoring. Zero/negative or below-LOQ denominators are unquantifiable; no epsilon is added.

The ratio is assay-relative, can exceed one, and is not absolute site occupancy or mutant-specific phosphorylation. Heterozygosity never triggers division by two. Total HER2 remains a separate assay-relative abundance diagnostic, not a protein concentration.

Reference groups and QC rules are frozen before target contrasts. WT1/WT2/WT3 remain distinct. A shared reference uses the mean of control log ratios (a geometric-mean ratio reference), not a ratio of pooled arithmetic means and not a favorable control selected after viewing effects.

## 5. Uncertainty and replicate hierarchy

Technical summaries retain within-pair P/H covariance:

```text
Var(log P - log H) ≈ Var(P)/E(P)^2 + Var(H)/E(H)^2
                     - 2 Cov(P,H)/(E(P)E(H))
```

Contrasts sharing reference error retain off-diagonal covariance. Biological summaries use distinct cultures and batches, never technical-view count. Where enabled, bootstrap resamples whole biological batches with nested cultures, technical observations, and control pairing intact.

Every interval records target, kind, level, assumptions, biological and technical counts, control-group identity, and small-sample status. Too few biological units produces `biological_precision_not_established` and descriptive ranges, not artificial confidence. Negative/null effects and ratios above one can pass measurement QC.

## 6. States and prohibited promotion

The workflow uses:

```text
software_prepared
acquisition_candidate
measurement_parse_rejected
measurement_qc_failed
measurement_qc_passed
biological_repeatability_not_established
measurement_qualified_for_declared_context
```

A synthetic fixture stops at `measurement_qc_passed` with `scientific_qualification=synthetic_software_fixture_only`. Real qualification requires the declared repeatability rule and all content/QC gates.

No Q2 state emits `assay_calibrated_component` or `qualified_activity_and_cell_rate_component`. `eligible_for_activity_fit=false`, `eligible_for_cell_rate_fit=false`, `patient_genotype_verified=false`, `ISPY1_transfer=prohibited`, and `clinical_release=false` remain enforced. The receipt does not satisfy the existing functional gate's `status=qualified` and held-out evaluation requirements.

## 7. Offline commands

From the workspace root:

```bash
# Current package: preparation/blocker report only
./.venv/Scripts/python.exe -m onkorag.workflows.qualify_erbb2_phosphorylation

# Explicitly supplied release (never infer permission from the article)
./.venv/Scripts/python.exe -m onkorag.workflows.qualify_erbb2_phosphorylation \
  --release path/to/release.json --observations path/to/observations.json

# Synthetic numerical fixture, explicitly separated from real qualification
./.venv/Scripts/python.exe -m onkorag.workflows.qualify_erbb2_phosphorylation \
  --release path/to/synthetic-release.json --observations path/to/synthetic-observations.json \
  --fixture-mode --output path/to/fixture-output

# Reimport and reject stale sources/configuration/artifacts
./.venv/Scripts/python.exe -m onkorag.workflows.qualify_erbb2_phosphorylation \
  --verify --output path/to/output
```

Default outputs are under `experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/<release-config-hash>/`. Source, observation, pairing, normalization, rights, profile, or implementation changes invalidate stale output. Identical replay resumes without overwriting sealed artifacts.
