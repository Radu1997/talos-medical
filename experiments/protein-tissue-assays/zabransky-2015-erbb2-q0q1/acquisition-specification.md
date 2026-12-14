# Acquisition specification: matched MCF-10A ERBB2 V777L molecular and cellular measurements

**Status:** proposed acquisition only; not initiated
**Current qualification:** `unqualified`
**Clinical boundary:** `patient_genotype_verified=false`; `clinical_release=false`
**Scope:** document-only specification for a future, separately authorized acquisition and qualification step

## 1. Purpose

Acquire a matched, replicate-level dataset for endogenous MCF-10A ERBB2 V777L knock-in cells and exact matched controls, containing:

1. phosphorylated HER2 at Tyr1248 (**pY1248**);
2. total HER2 in the same lysate/lane;
3. longitudinal viable-cell counts in the same declared experimental context; and
4. optionally, a separate apoptosis/death time course linked to the same biological cultures and times.

The immediate blocker is not a lack of folds or model complexity. It is the absence of exact clone/haplotype identity, replicate-level measurements, plate/batch/well hierarchy, and molecular-to-cellular linkage.

This document authorizes preparation of the specification only. It does **not** authorize acquisition, author/rights-holder contact, restricted access, wet-lab work, figure digitization, Q2/Q3 qualification, fitting, splitting, training, folding, GPU use, deployment, M1 promotion, or Git commits.

## 2. Acceptable acquisition routes

A future acquisition may use either route, with the same evidence requirements:

- **Archived primary evidence:** original replicate-level files, raw images/instrument output, clone records, plate maps, and analysis provenance from the experimental source.
- **Prospective experimental evidence:** a separately approved experiment designed to produce the required primary evidence and metadata.

Publication figures, summary means/SEM, IC50 tables, manually transcribed graph values, or digitized plots are not substitutes for the requested primary observations. If only those materials are available, record the result as `metadata_only_insufficient` and stop.

Any future data package must be placed in a **new** `experiments/protein-tissue-assays/<new-release>/` directory. Existing Q0/Q1 source files, ledgers, receipts, M0/M1 artifacts, and historical seals must not be overwritten or relabeled.

## 3. Primary experimental context

### 3.1 Required target and controls

**Target**

- MCF-10A cells with a heterozygous, endogenous ERBB2 V777L knock-in.
- Declared change `c.2329G>T`, candidate reference mapping `NP_004439.2:p.Val777Leu`; the complete assayed allele/clone identity must still be established.
- Endogenous expression context; not stable cDNA overexpression.
- No engineered PIK3CA E545K in the primary single-knock-in target context.

**Controls**

- At least one exactly defined, matched wild-type targeting control from the same experimental campaign is required for the primary comparison.
- Parental MCF-10A is a separate secondary control, not a replacement for the targeted-WT control.
- If Targeted WT 1/2/3 or multiple V777L clones are supplied, retain every clone separately. Do not pool them into an anonymous “WT” or “V777L” average.

The minimum biological gate is one exactly defined target and one exactly defined matched control in the same context. Additional independent clones are preferred and are necessary for any claim intended to generalize beyond one clone.

### 3.2 Required culture condition

The primary source-compatible condition is:

- 2D culture;
- DMEM/F12 1:1 assay medium;
- 1% charcoal/dextran-stripped FBS;
- **0.2 ng/mL EGF**;
- untreated cells for the primary comparison;
- common initial cell count across compared clones.

Record actual insulin, hydrocortisone, cholera toxin, antibiotic, and other supplement identities/concentrations rather than assuming that assay-medium concentrations equal maintenance-medium concentrations. Record maintenance medium separately.

The source-compatible proliferation protocol used 20,000 cells/well in six-well dishes, medium changes every third day, and counts on days 1, 3, 5, and 7. These are protocol anchors for comparability, not values to impute into an archive. Any different actual design must be recorded as such and must not be described as an exact replication.

Do not pool the primary context with EGF-free or 20 ng/mL EGF arms, MCF7, PIK3CA E545K single/double knock-ins, HER2 overexpression, 3D Matrigel, drug treatment, soft agar, migration, xenograft, or HEK293T contexts. Optional additional arms require separate context IDs and analysis domains.

The unresolved publication discrepancy between **20 ng/µL** and **20 ng/mL** in drug-assay materials must not be propagated into this untreated 0.2 ng/mL EGF specification.

## 4. Exact biological identity package

Request the following for every target and control clone:

| Field group | Required evidence |
|---|---|
| Clone identity | Original clone ID, parental line, supplier, derivation laboratory, targeting campaign, passage, and clone-to-assay mapping |
| Authentication | Parental and derivative STR records where available; mycoplasma test method, date, and result; no assumed negative status |
| ERBB2 engineering | Targeting vector, engineering method, targeted locus, zygosity, transgene/copy state, selection/cassette history, and exact post-Cre residual sequence |
| Sequence | Complete assayed transcript/protein sequence where required for exact matching, accession/version used for annotation, variant list, sequence length, and SHA-256 |
| Haplotype | Full phased haplotype or explicit phasing limitations; other ERBB2 variants and engineered/off-target edits; no inference from V777L-only reconstruction |
| Construct state | Expression vector where applicable, tags, truncations, insertions, and residual targeting sequence |
| Background | PIK3CA allele state and other relevant alterations; complete genotype status must be stated rather than presumed |
| HER2 abundance/state | ERBB2 copy/amplification measurements where available, total HER2, and surface HER2 where available, each with method and replicate identity |
| Culture history | Passage, confluence, medium changes, matrix/coating, oxygen/hypoxia, temperature/CO2, and any synchronization or pre-assay treatment |

Reference accessions `NM_004448.3`, `NM_004448.4`, and `NP_004439.2` are mapping references, not evidence of the complete clone sequence. If complete identity cannot be recovered, mark the missing field `unknown` and fail the exact-identity gate; do not fill a convenient reference sequence into the clone record.

## 5. Biological batches, sister wells, and time linkage

### 5.1 Minimum replicate design

For a prospective or suitably archived design:

- at least **3 independent biological batches**, distinguished by actual independent culture/inoculum/experimental dates;
- technical wells retained with their own IDs and nested within biological batches, never counted as independent biological evidence;
- at least **4 informative post-baseline time points** spanning early and growth phases before confluence saturation;
- a measured common baseline and, for source compatibility, follow-up times at 24, 72, 120, and 168 hours where feasible;
- randomized well positions, with the plate layout retained, so clone is not confounded with plate/edge position;
- matched target/control samples within each biological batch.

Actual timestamps are primary. Record `time_hours` and the definition of time zero; do not recover precise times from “day 1” labels alone. Retain all time points, including zero/negative findings and exclusions.

### 5.2 Required linkage

Each molecular/cellular linkage unit must resolve to:

```text
biological_batch_id
  → clone_id + independent_culture_id
    → sister_well_group_id + time_hours
      → lysate well(s): pY1248 + total HER2 + loading control
      → viable-count well(s)
      → optional apoptosis/death well(s)
```

Sister wells must originate from the same biological culture and declared condition. Because counting and lysis may be destructive, use time-specific sister wells rather than pretending that one well supplied every measurement. Every destructive time point must have its own well identity and sister-well group.

A shared cell-line name or nominal EGF condition is not sufficient linkage. If the archive cannot establish `biological_batch_id`, `clone_id`, `sister_well_group_id`, and `time_hours`, it cannot satisfy the matched molecular-to-cellular acquisition target.

## 6. Molecular measurement package: pY1248 and total HER2

### 6.1 Required measurements

For every lysate/lane, acquire:

- pHER2 Tyr1248 signal;
- total-HER2 signal from the same biological lysate, with lane/reprobing relationship explicit;
- loading-control signal, normally GAPDH for source comparability;
- raw and background-corrected intensities, with the numerator and denominator retained separately;
- control-normalized pY1248/total-HER2 ratio only as a derived field accompanied by its formula and normalization group.

For source comparability, record whether antibodies correspond to Millipore 06-229 for pHER2 Tyr1248, Cell Signaling Technology 2242 for total HER2, and Cell Signaling Technology 5174 for GAPDH. Actual supplier, catalog, host, lot, dilution, and validation information are required for each antibody used; do not impute a missing lot from the publication.

The source-compatible lysate harvest was 48 hours after cells were washed and seeded in the indicated medium. A single 48-hour molecular measurement may support later activity-only review. A longitudinal activity-to-cell-rate review additionally requires molecular measurements at the preregistered times used for the association, linked to the corresponding count sister wells.

### 6.2 Raw image and densitometry evidence

Request:

- original uncropped blot images in their native format, plus immutable SHA-256 hashes;
- all exposures and image-acquisition metadata, including exposure time, detector settings, and saturation flags;
- molecular-weight markers, expected band identities, complete lane maps, and clone/batch/time mapping for every lane;
- all removed/cropped lanes and exclusions, with reasons and timestamps;
- linear-range or exposure-series evidence and any censoring/saturation decisions;
- densitometry regions of interest, background method, software/version, analysis settings, and unedited output;
- matched WT/reference and appropriate negative/positive controls;
- technical and biological replicate identities, measurement uncertainty, and repeatability information where available.

The ratio must remain a relative blot endpoint, not an absolute kinase catalytic rate. Do not substitute RNA, generic pathway enrichment, total HER2 alone, pLDDT, or a structural prediction for pY1248.

A mean ± SEM without its replicate identities, raw numerator/denominator, batch, and denominator does not satisfy this package.

## 7. Longitudinal viable-cell measurement package

### 7.1 Required observations

Acquire absolute viable-cell counts per well over time, including:

- raw instrument/output files and native count values;
- actual `time_hours`, plate ID, well ID, clone ID, biological batch, and sister-well group;
- initial seeded count and measured baseline count, distinguished explicitly;
- count method, instrument, settings, operator where available, and calibration/QC evidence;
- live/dead discrimination method and viability definition;
- dilution factor, sampled volume, suspension volume, repeated-count relationship, and any segmentation settings;
- confluence or saturation assessment, detection limits, censoring flags, zeros, and excluded wells with reasons;
- normalization formula and first-time-point reference where relative proliferation is also supplied.

Absolute counts must remain available even if relative proliferation is the intended derived endpoint. Do not retain only fold-change values.

ATP luminescence, Alamar Blue, crystal violet, confluence, or another proxy is acceptable only as a separately declared `count_equivalent` with calibration against viable-cell counts in the same context. Otherwise, retain it as a different endpoint and do not use it to satisfy the viable-count requirement.

### 7.2 Time and rate boundaries

Store observed time in hours. Any later rate derivation must use `day^-1` with an explicit observation model.

Longitudinal viable counts alone can support estimation of a **net growth rate**. They cannot, by themselves, identify separate proliferation and death rates. Missing death data must not be repaired by assigning the same net slope to both `base_proliferation_per_day` and `death_per_day`.

If saturation is present, retain the measurements and saturation metadata; do not discard late points merely to simplify a future fit.

## 8. Optional apoptosis/death package

This package is optional for an activity-only or net-growth acquisition, but mandatory if the future goal is to estimate separate proliferation and death rates.

Request a separate apoptosis/death time course linked to the same biological batches, clones, conditions, sister-well groups, and times as the viable counts. Include:

- assay type and biological interpretation, including marker and detection method;
- raw native output, such as event-level flow files or original images, with hashes;
- per-well viable/apoptotic/dead counts or fractions, denominators, and actual units;
- gates, compensation, segmentation, thresholds, controls, and analyst/software versions;
- technical and biological replicate IDs, time in hours, uncertainty, QC, and exclusions;
- evidence that the death readout and viable-count definition are compatible rather than contradictory measurements of different well populations.

A single endpoint death measurement is not a death time course. If this package is absent or inadequately linked, label the result `net_growth_only`; leave separate proliferation/death mapping unresolved.

## 9. Required future data tables and identifiers

The names below describe **future acquisition artifacts only**. This specification does not create observation CSV files or qualify them.

### 9.1 Shared identity fields

Every molecular, count, and optional death observation must carry:

```text
schema_version, source_id, source_sha256, observation_id
cell_context_id, clone_id, independent_culture_id
transcript_accession_version, protein_accession_version, sequence_sha256
haplotype, phasing_status, zygosity, engineering_method
background_alterations, expression_context
biological_batch_id, biological_replicate_id, technical_replicate_id
plate_id, well_id, sister_well_group_id, control_group_id
endpoint, value, units, time_hours, time_zero_definition
measurement_process, measurement_uncertainty, censoring, exclusions
source_observation_origin, processed_from, rights_receipt_id
clinical_release=false
```

Use `unknown` or null for genuinely unavailable metadata, but recognize that missing mandatory fields still fail the corresponding acquisition gate. Unknown is not permission to impute.

### 9.2 Molecular long-form fields

In addition to shared identity fields:

```text
raw_image_id, exposure_id, lane_id, lane_map_id
antibody_target, supplier, catalog, host, lot, dilution
raw_pY1248_intensity, raw_total_HER2_intensity, raw_loading_control_intensity
background_method, corrected_numerator, corrected_denominator
normalization_group_id, normalization_formula, control_scaling
exposure_time, linear_range_status, saturation_status
measurement_repeat_id, exclusion_reason
```

### 9.3 Viable-count long-form fields

```text
raw_output_file_id, count_method, instrument, calibration_id
viable_count, count_units, viability_definition
sample_volume, suspension_volume, dilution_factor
seeded_count, baseline_count, relative_count
normalization_formula, confluence_status
saturation_status, detection_limit, censoring_flag, exclusion_reason
```

### 9.4 Optional death long-form fields

```text
death_assay, marker, raw_output_file_id
viable_events, apoptotic_events, dead_events, total_events
death_fraction, fraction_denominator, gates_or_segmentation_id
control_group_id, qc_status, exclusion_reason
```

## 10. Provenance, integrity, and rights package

Every acquired release must include:

1. immutable original files with byte counts and SHA-256;
2. source/final URLs or documented transfer provenance, retrieval dates, and custodian/laboratory identity;
3. relationships among raw images, instrument output, processed tables, clone records, and plate maps;
4. transformation code, software versions, input/output hashes, and a complete exclusions log;
5. duplicate handling that does not inflate biological sample size;
6. explicit rights for storage, processing, derivative-model use/training, and any intended redistribution;
7. separate terms for numeric tables, blot images, instrument files, and sequence/clone records where applicable;
8. privacy/consent scope, limited to established cell lines unless separately approved;
9. an acquisition receipt listing missing fields and failed gates.

Publication readability does not grant training or redistribution rights. The current article/supplement rights receipt does not extend to newly acquired numeric or image files. Any rights-holder request or material/data transfer requires separate authorization and a preserved request/response record.

No paywall bypass, credential sharing, restricted-data transfer, patient-record acquisition, or donor-identifier collection is included. Unclear intended-use rights result in `metadata_only_rights_unresolved` and fail closed.

## 11. Acquisition acceptance gates

Acceptance here means only that a package is ready for later review. It does not mean Q2/Q3 qualification, model eligibility, or M1 promotion.

| Gate | Required outcome | Failure state |
|---|---|---|
| Provenance and integrity | Original files, relationships, byte counts, hashes, and transformation history verified | `rejected_provenance` |
| Intended-use rights | Required processing/model rights explicit for the acquired artifacts | `metadata_only_rights_unresolved` |
| Exact biological identity | Exact target/control clones, sequence/haplotype, background, and clone-to-assay mapping resolved | `rejected_context_identity` |
| Culture/context match | Primary 2D, 0.2 ng/mL EGF, untreated MCF-10A single-KI context and separate controls preserved | `rejected_context_mismatch` |
| Replicate/linkage structure | Biological batches, nested technical wells, sister-well groups, and actual times resolved | `rejected_linkage` |
| Molecular evidence | Raw pY1248 and total-HER2 observations, controls, images/lanes, normalization, and uncertainty available | `insufficient_for_q2_review` |
| Longitudinal viable counts | Absolute counts at sufficient times, count QC, batch/plate/well metadata, and molecular linkage available | `insufficient_for_q3_review` |
| Separate-rate evidence | Optional linked death time course adequate for a later identifiability review | `net_growth_only` |

### Permitted acquisition labels

- `candidate_for_q2_review`: provenance, rights, exact context, linkage, and molecular package are complete enough to inspect under a separately authorized Q2 step.
- `candidate_for_q3_review`: the Q2-candidate requirements plus longitudinal viable-count and molecular/cellular linkage packages are complete enough to inspect under a separately authorized Q3 step.
- `net_growth_only`: viable counts are present but separate death evidence is absent or inadequate.
- `metadata_only_insufficient`: only summaries, figures, or incomplete metadata are available.
- `rejected`: a mandatory provenance, context, rights, or linkage gate failed.

None of these labels changes the existing `unqualified` qualification or permits fitting.

## 12. Immediate rejection and non-substitution rules

Reject the stated acquisition target if the material consists only of:

- displayed blot lanes, normalized bars, mean ± SEM, or digitized values without replicate-level primary measurements;
- MCF7, double-KI, overexpression, 3D, drug-treated, migration, soft-agar, xenograft, or HEK293T observations offered as the primary MCF-10A single-KI context;
- pooled target/control clones with no clone-to-assay mapping;
- pY1248 ratios without raw numerator/denominator and normalization provenance;
- longitudinal fold-change values without absolute viable counts and actual times;
- technical wells presented as independent biological batches;
- nominal cell-line/condition matching without sister-well linkage;
- net growth offered as separate proliferation and death rates;
- unclear rights offered as implicit training permission.

Partial material may be archived with explicit unknowns, but it must not be promoted as a matched acquisition.

## 13. Delivery checklist for a future acquisition

A future acquirer should return this checklist with actual file names, hashes, and missing-field decisions:

- [ ] Exact V777L and matched-WT clone identity package
- [ ] Parental and targeted controls kept separate
- [ ] Culture/EGF/serum/media and passage records
- [ ] Biological-batch, plate, well, and sister-well maps
- [ ] Actual time-zero definition and timestamps in hours
- [ ] Native uncropped blot images and complete lane maps
- [ ] Raw pY1248, total-HER2, and loading-control intensities
- [ ] Antibody lots, exposure/linear-range, densitometry, and uncertainty evidence
- [ ] Absolute longitudinal viable counts and raw instrument output
- [ ] Count calibration, viability definition, confluence/saturation, and exclusions
- [ ] Optional linked apoptosis/death time course or `net_growth_only`
- [ ] Original-file and transformation hashes
- [ ] Rights/privacy receipt for every acquired artifact class
- [ ] Acquisition acceptance label and unresolved blockers
- [ ] `clinical_release=false` and no ISPY1/patient-specific linkage

## 14. Explicit non-goals for this document

No observation dataset was created or downloaded. No authors or rights holders were contacted. No figure was digitized. No Q2/Q3 qualification, observation CSV, split, SBC, activity/cell-rate fit, training, folding, GPU job, deployment, source-data modification, M0/M1 alteration, M1 promotion, or Git commit was performed.

The existing M1 scenario remains authored and unchanged. No patient-specific effect, ISPY1 transfer, tissue prediction validation, synthetic-ST/MRI assay truth, or clinical release is claimed.
