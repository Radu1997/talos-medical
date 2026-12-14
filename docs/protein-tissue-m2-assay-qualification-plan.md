# M2 assay-data qualification plan: ERBB2 activity to cell-transition rate

Planning record, 14 December 2026. This is the next-step plan requested after the [M0/M1 implementation](protein-tissue-uncertainty-implementation.md). It implements the gates in the [original research handoff](protein-tissue-uncertainty-handoff.md), not M2 itself.

**No assay dataset has been qualified or downloaded. No model has been fitted. No code, scenario, structure, source-data or sealed-artifact changes are made by this plan. No new folds, training, GPU jobs, provider calls, deployments or Git commits are included.**

All repository paths are relative to `C:/Users/radur/Desktop/onkorag`; proposed package files are under `src/onkorag`.

## 1. Decision and target

Pursue a small, fail-closed qualification program before implementing a calibrated bridge:

```text
Exact ERBB2 haplotype + expression/cellular context
  → measured HER2 Y1248 phosphorylation relative to total HER2
  → measured longitudinal viable-cell dynamics in the same context
  → conditionally calibrated cell-transition rates, only if identifiable
  → replacement of only the corresponding M1 scenario arrow
```

The preferred molecular endpoint is **HER2 Y1248 phosphorylation normalized to total HER2**, not generic “ERBB2 activity.” The preferred initial context is **MCF10A with heterozygous endogenous ERBB2 V777L knock-in under a declared low-EGF condition**, with its matched control clones and exact background. The initial variant of interest is V777L because it is represented in the cached sequence comparison and has relevant breast-cell assay literature. It is not a verified genotype of `ISPY1_1002`.

This is a qualification preference, not a license to merge contexts. Overexpression, endogenous knock-in, co-mutant PIK3CA, Ba/F3 transformation, soft-agar colony formation, migration and in-vivo growth are distinct endpoints/contexts. They must not be pooled into a universal activity score or proliferation rate.

Three separate outcomes are possible:

| Outcome | Permission | Required evidence |
|---|---|---|
| `unqualified` | Keep M1 authored assumptions unchanged; report missing data | Default now, and whenever a gate fails |
| `qualified_activity_endpoint_only` | Calibrate the declared phosphorylation endpoint within its assay domain; leave cell rates authored | Exact sequence/context, usable measurements, measurement model and held-out endpoint evaluation |
| `qualified_activity_and_cell_rate_component` | Replace only the supported activity-to-cell-rate arrow for the declared context | Additionally, compatible longitudinal counts, identifiable rates, held-out rate prediction and complete receipts |

Even the last outcome is not `validated_tissue_prediction`, a patient-specific effect or a clinical release. It does not validate the tissue ODE, synthetic ST, tissue composition, spatial support or MRI observation model.

## 2. What the initial source review establishes—and does not

### Candidate A: endogenous knock-in breast-cell panel

Zabransky et al. generated heterozygous ERBB2 knock-in MCF10A and MCF7 panels, measured HER2-family phosphorylation, total protein and proliferation, and explicitly showed that signaling did not necessarily increase proliferation. The MCF10A V777L comparison under 0.2 ng/mL EGF is the first candidate to inspect for paired molecular and longitudinal cell-count evidence. Their results also show why PIK3CA background, expression system and cellular endpoint must remain explicit. [PMC primary article](https://pmc.ncbi.nlm.nih.gov/articles/PMC4653184/)

**Current qualification status: candidate only.** Main-text methods describe immunoblotting after a stated incubation and proliferation assays with details deferred to the supplement. This does not yet establish raw longitudinal counts, aligned molecular/cellular replicates, usable measurement errors or permission for model training. The displayed EGF concentration in an extracted drug-methods passage must also be checked against the supplement rather than silently reconciling units from the results text.

### Candidate B: overexpression and biochemical assays

Bose et al. measured recombinant kinase activity, cellular phosphorylation, total HER2 and several growth phenotypes. The paper reports V777L effects and includes controls and quantitative processing descriptions. It also makes context differences explicit: retroviral overexpression, partner expression and mutation-specific phenotypes matter. [PMC primary article](https://pmc.ncbi.nlm.nih.gov/articles/PMC3570596/)

**Current qualification status: separate-context candidate only.** Do not transfer a recombinant kinase-domain effect or overexpressed MCF10A signal directly to an endogenous knock-in rate. A soft-agar colony count, endpoint Alamar Blue measurement, 3D morphology or xenograft volume is not automatically a two-dimensional viable-cell proliferation/death rate. If numeric source data are available, this study can support a separately scoped activity model or an external transfer check; it cannot be silently pooled with Candidate A.

### Candidate C: large mutation panel in Ba/F3 cells

Ishiyama et al. provide a broad functional mutation screen, a documented Ba/F3 proliferation assay and supplementary material. Their assay is a different cellular context and readout, not a matched breast-cell phosphorylation-to-rate bridge. [PMC primary article](https://pmc.ncbi.nlm.nih.gov/articles/PMC10152233/)

**Current qualification status: separate benchmark candidate only.** Inspect Supplementary Table S3 and the usage terms before deciding whether it supports an independent activity classification benchmark. Do not use a different assay's binary driver status, ATP endpoint or inhibitor response as the preferred phosphorylation endpoint or as calibrated MCF10A rates.

ProteinGym remains a possible source-discovery route, not an already qualified ERBB2 dataset. Freeze its exact release and assay definitions if a relevant record is found; do not pool abundance, binding, fitness and catalytic readouts. [ProteinGym downloads](https://proteingym.org/download)

### No numerical extraction yet

No graph values were transcribed during this planning step. Figure pixels, digitized bars, summary means or published IC50 values are not equivalent to replicate-level observations. If digitization is later authorized, label it as secondary processed evidence, retain coordinates/uncertainty and never treat visual precision as biological precision.

## 3. Blocking sequence and structure identity checks

The existing sealed audit records three ERBB2 candidates, all with unverified isoform and incomplete molecular context. Relative to the first cached sequence—not declared WT—the `36d5340d6c4e2c12896d9bf7` candidate differs at **K427N and V777L**. The third differs at **K427N and I767M**. Null mutation labels do not establish WT. [Existing structure audit](../../../experiments/protein-tissue-bridge/ISPY1_1002/9c8df1cf77732b7ef0796a18/structure-audit.json)

Consequences:

1. A V777L-only assay is **not an exact sequence match** to a K427N/V777L cached structure. Both edits, the transcript and their phasing must match the actual assayed construct.
2. Determine whether K427N is a reference/isoform difference, a germline background allele, an engineered edit or another variant. Do not remove it merely to make the structure convenient.
3. Establish an accession-versioned transcript and protein sequence. Map genomic, CDS and protein HGVS independently and verify every residue against the actual sequence. `NP_004439.2:p.V777L` is a candidate protein mapping, not proof that all constructs share one haplotype.
4. Record the complete assayed sequence hash, length, zygosity/phasing, expression vector, tags, truncations and background edits. An isolated monomeric full-length prediction does not establish the cellular dimer/partner context.
5. Retain local structural descriptors only where represented and mapped. A full-length CA trace does not validate every domain, interface, PTM or ligand-bound state.
6. No new fold is needed for data qualification. If no exact compatible structure exists, run the sequence/context baseline and report the structure-augmented arm as unavailable. A separately authorized future fold would still require exact context and independent QC; it would not itself supply functional evidence.

**Hard stop:** any unresolved haplotype, phasing, chain mapping or material molecular-context mismatch excludes that row from exact structure reuse. Partial evidence may remain visible with an explicit partial/unknown status.

## 4. Qualification workflow and stop conditions

### Q0 — Freeze source identity and use rights

For every candidate article, supplement, repository file and accession record, capture:

- DOI/PMID, publisher and repository URLs, title, version, release and retrieval timestamp;
- immutable source bytes and SHA-256, with file names and any supplementary-file relationships;
- article/data license, database terms, permitted research use, redistribution and derivative-model rights;
- whether source data are raw, processed, digitized, simulated or manually curated;
- donor/patient identifiers and consent restrictions, if any; prefer deidentified public cell-line data;
- author/contact request and response, where numerical data or permission is missing.

Do not equate “readable on the web” with permission to redistribute or train. If terms are unclear, store only the metadata ledger and seek clarification. No paywall bypass, credential sharing or restricted-data transfer.

**Output:** proposed `experiments/protein-tissue-assays/<release>/source-ledger.json` and `rights-receipt.json`.

**Stop:** unclear usage rights for the intended artifact, missing provenance or unverifiable bytes.

### Q1 — Inventory exact variants and experimental contexts

Create one context record per actual experimental unit, not per gene name. Required fields include:

- exact transcript/protein accessions and versions, sequence hashes and full variant/haplotype list;
- clone ID, parental line, supplier, authentication and mycoplasma status where reported;
- engineering method, heterozygosity/zygosity, transgene/copy-number/expression status;
- ERBB2 amplification/overexpression, total HER2 and surface HER2 measurements;
- PIK3CA and other relevant background alterations, including E545K and allele state;
- EGFR/HER3 partner expression, ligand/EGF concentration and units, serum and media;
- 2D/3D culture, matrix, oxygen/hypoxia, confluence, passage and treatment conditions;
- plate, batch, biological replicate, technical replicate, sister-well/aliquot and time linkage;
- what was not measured, with `unknown`, not an assumed normal value.

Separate overexpression from endogenous knock-in and single from double knock-in before any outcome analysis. Preserve zero/negative findings and controls.

**Output:** proposed `variant-context-ledger.json` with explicit `exact`, `partial`, `ambiguous`, `mismatched` and `unknown` states.

**Stop:** fewer than one exactly defined reference/control and one exactly defined target in the same context; unresolved construct/clone background; conflated replicate units.

### Q2 — Qualify the phosphorylation measurement model

The target record is a measured ratio or model of **pHER2(Y1248) / total HER2** with an explicit antibody/phosphosite identity, normalization and time. Do not replace it with RNA, generic pathway enrichment, total HER2 or pLDDT.

Required evidence:

- raw or processed band/image intensities, exposure and linear-range information where available;
- antibody identity, lot where available, phosphosite, loading control and total-HER2 normalization;
- molecular-weight/lane identity and any removed lanes or exclusions;
- matched WT/reference and negative/positive controls;
- technical and biological replicate IDs, batch and time point;
- normalization formula, control scaling, censoring/saturation and measurement uncertainty;
- same context and time linkage to the cell-count assay, preferably sister wells split from one biological culture.

Preserve replicate measurements in long form. A mean ± SEM without its replicate count, batch or denominator does not qualify as a latent activity truth. Blot quantification is a relative assay endpoint, not an absolute kinase catalytic rate.

**Output:** proposed `phosphorylation-observations.csv` and `activity-assay-receipt.json`.

**Stop:** no usable reference/normalization, ambiguous phosphosite, saturated or irreproducible measurements without an uncertainty model, or no exact context. Failure leaves both functional and tissue rates authored.

### Q3 — Qualify longitudinal cell-transition rates

The primary cellular observable is **viable-cell count or a validated count-equivalent over time**, with time recorded in hours and rates derived in `day^-1`. ATP luminescence or confluence is acceptable only if its relationship to viable-cell count is explicitly modeled and qualified in the same context.

Minimum design for a prospective or suitably archived experiment:

- matched control and target clones, with a common initial count and randomized well positions;
- at least three independent biological batches; technical wells remain nested, not independent evidence;
- at least four informative time points spanning early and growth phases before confluence saturation;
- repeated viable counts plus a separate apoptosis/death readout when separate proliferation and death rates are required;
- synchronized sister-well phosphorylation and total-HER2 measurements at declared times;
- batch, plate, passage, media, EGF, serum, oxygen, matrix and confluence recorded;
- count calibration, segmentation/QC and uncertainty retained.

The basic summary

```text
net_growth_rate = d log(viable_cell_count) / dt
```

can estimate a **net** rate under an explicit observation model. It cannot by itself identify separate proliferation and death rates. Do not force net growth into both M1 `base_proliferation_per_day` and `death_per_day`. Either estimate both using additional death/time-course evidence or export only a net-growth endpoint and leave the separate-rate mapping unresolved.

If saturation matters, fit a declared count-model/saturation form rather than using the M1 fixed-domain tissue fractions as if they were well counts. No slope from a two-point endpoint is promoted without an explicit error/identifiability analysis.

**Output:** proposed `cell-count-observations.csv`, `cellular-assay-receipt.json` and `rate-identifiability.json`.

**Stop:** no longitudinal observations, no shared context/linkage, unresolved time units, uncalibrated count proxy, or nonidentifiable separate rates. The allowed fallback is `qualified_activity_endpoint_only`, not an inferred cell rate.

### Q4 — Freeze partitions before fitting or inspecting test outcomes

Generate and seal `split-manifest.json` from qualified metadata and stable cluster IDs, with no outcome-based selection. The exact groups depend on the inventory; do not invent counts now.

Required partitions:

1. **Training:** sequence/context and structure-augmented models see the same allowed training rows.
2. **Calibration:** disjoint exact variants/haplotypes and batches for predictive-uncertainty calibration.
3. **Final variant-holdout test:** whole variants/haplotypes, including all clones, wells, times and batches, unseen in fitting/calibration.
4. **Context-transfer evaluation:** a separately held-out cell context or assay batch. Do not mix it into the variant-interpolation claim.

Keep biological replicates together; choose and document whether technical wells are also kept within a cluster. Prevent the same variant/control normalization group, source figure, processed replicate or structure from appearing on both sides of a split. Deduplicate source records before calculating evidence size.

V777L can support a narrowly scoped component evaluation. It cannot by itself demonstrate general structure-based transfer across variants. For a structure-utility claim, hold out multiple independent variants spanning the declared domain and report the actual cluster count. If there are too few independent variants/batches for stable uncertainty, mark the result exploratory and do not emit a broad promotion claim.

Freeze `minimum_useful_gain`, primary metric, model-form alternatives, hyperparameter budget, calibration method and analysis code hash before final test evaluation. Any later change requires a new untouched evaluation set or an explicitly exploratory label.

**Stop:** no independent held-out cluster or unresolved leakage. Technical replicate count does not rescue this gate.

## 5. Model and evaluation contract after qualification

### Molecular endpoint model

Start with a small hierarchical regression/mechanistic assay model, not a neural network:

- outcome: normalized pY1248/total-HER2 assay measurement, with its actual likelihood and control normalization;
- predictors: exact haplotype, declared cellular context and total abundance as separate quantities;
- batch/clone/replicate effects and technical measurement error where supported;
- a small number of preregistered local CA descriptors only for exact mapped structures;
- no pLDDT-driven activity coefficient, fold-seed ensemble interpretation or high-dimensional structure embedding in the first model.

Compare on **identical examples and splits**:

1. intercept/context and control-only model;
2. exact sequence/variant/context baseline;
3. structure-augmented model;
4. shuffled structure assignment within permitted exact-context mappings;
5. confidence-only model;
6. missingness-only model.

A single-target activity fit may be scientifically useful without demonstrating that structure adds value. Report that distinction explicitly.

### Activity-to-cell-rate model

Model count trajectories and their measurement process directly, using joint molecular/cellular records and explicit batch effects. Estimate a conditional association between pY1248 and rate only within the declared context. Do not call observational regression causal mediation.

If kinase inhibitors or other perturbations are used, retain their dose, time and off-target/context effects. A perturbation affecting several pathways does not identify a unique pY1248 mechanism. No intervention claim without an appropriate perturbation/rescue design.

Keep activity, abundance and cell context distinct. Matching tissue or count trajectories cannot uniquely identify all three. Use structural alternatives and model-discrepancy terms with their own uncertainty; do not choose whichever form happens to fit the final test best.

### Primary evaluation

- Primary endpoint score: a proper probabilistic score, preferably held-out log predictive density when the likelihood supports it; otherwise CRPS with the declared predictive distribution.
- Secondary errors: held-out RMSE/MAE on the actual assay scale and rate scale; never mix readout units.
- Calibration: empirical coverage and width of declared predictive intervals, assessed at variant/batch-cluster level.
- Structure value: paired difference against sequence/context on the same held-out clusters, with clustered uncertainty across variants and batches—not a bootstrap treating wells as independent.
- Rate value: predictive performance for future counts/rates and interval coverage, not just in-sample trajectory agreement.

Set the minimum useful predictive gain from technical-control repeatability and intended use before fitting; record its numeric value and rationale in `split-manifest.json`. Do not retrofit a tiny score improvement into biological usefulness. With few independent variants, provide leave-one-variant-out estimates and exact/cluster-aware intervals where feasible; otherwise label all effect estimates exploratory and avoid a narrow confidence claim.

### Algorithm checks versus scientific qualification

Use a separately authored small generative fixture for SBC ranks and posterior-predictive software checks. Passing those tests validates only computational behavior under that fixture. It is not biological validation and cannot pass Q0–Q4 or the M2 scientific gate.

The real held-out assay and cellular data must determine scientific qualification. No mocked endpoint, synthetic ST count, generated tissue fraction or MRI-derived value may be substituted for measured assay truth.

## 6. Proposed data and receipt contracts

These are proposed future files, not current datasets:

```text
experiments/protein-tissue-assays/<frozen-release>/
  source-ledger.json
  rights-receipt.json
  variant-context-ledger.json
  phosphorylation-observations.csv
  cell-count-observations.csv
  activity-assay-receipt.json
  cellular-assay-receipt.json
  rate-identifiability.json
  split-manifest.json
  activity-model-receipt.json
  cell-rate-receipt.json
  assay-domain-receipt.json
  held-out-evaluation.json
  qualification-decision.json
  manifest.json
```

Minimum shared observation identity:

```text
schema_version, source_id, source_sha256, observation_id
transcript_accession_version, protein_accession_version, sequence_sha256
haplotype, phasing_status, zygosity, engineering_method
cell_context_id, clone_id, background_alterations, expression_context
endpoint, value, units, normalization, time_value, time_unit
biological_batch_id, biological_replicate_id, technical_replicate_id
plate_id, well_id, sister_well_group_id, control_group_id
measurement_process, measurement_uncertainty, censoring, exclusions
source_observation_origin, processed_from, rights_receipt
split_id, calibration_status, clinical_release=false
```

Use `null`/`unknown` for unavailable fields; do not fill missing biological context with a convenient default. Raw source files remain immutable. Every derived file records transformation code/input hashes. Duplicate records split integration weight but do not increase biological sample size.

### Functional gate extension required during implementation

The existing `functional_mode_gate` checks qualified assay status, endpoint/context, held-out evaluation and exact sequence. That is necessary but insufficient for replacing the cell-rate arrow.

A future, versioned rate-link receipt must additionally verify:

- molecular endpoint identity and assay domain;
- exact context and sequence/structure mapping;
- longitudinal cellular observation receipt and time units;
- matched biological linkage, not merely the same cell-line name;
- rate identifiability, including whether proliferation/death are separable;
- held-out predictive evaluation and calibration receipts;
- source rights, immutable inputs and code hashes;
- `patient_genotype_verified=false` for I-SPY1 and no tissue/patient promotion.

`held_out_evaluation=passed` on phosphorylation alone must never unlock a calibrated proliferation/death rate. No gate may be weakened merely to turn the existing authored scenario green.

## 7. Implementation sequence after data qualification

1. **Qualification-only adapter:** ingest immutable metadata and observations, return detailed exclusion reasons. Proposed package module: `integrations/protein_assay_evidence.py`.
2. **Contract tests:** proposed `tests/test_protein_assay_evidence.py` for exact haplotype/isoform/context, units, replicate grouping, controls, measurement errors, rights and unknown states.
3. **Frozen split receipt:** fail on source/variant/batch/replicate leakage and outcome-dependent changes. Proposed `workflows/protein_assay_qualification.py`.
4. **Small activity model:** fit only on qualified measured training data, then calibrate and evaluate exactly once on locked test rows.
5. **Cell-rate model only if Q3 passes:** estimate the supported endpoint, including nonidentifiability/OOD states. Proposed `model/activity_cell_rate.py` and `tests/test_activity_cell_rate.py`.
6. **Computational checks:** independent generative SBC/posterior-predictive fixture, labeled synthetic; numerical and biological claims remain separate.
7. **Narrow integration:** replace only the qualified molecular/rate input in a new configuration. Preserve M1's sealed output and authored baseline for comparison. Propagate every other unknown arrow as an assumption.
8. **Evidence report:** show actual observations, domain, residuals, held-out scores/calibration, alternative-model disagreement and abstentions. Do not show only a favorable fitted curve.
9. **Final regression:** rerun the 227-test M0/M1 baseline plus the new tests; report observed totals rather than assuming a number in advance.

No patient-specific link is created by this program. `ISPY1_1002` remains genotype-unverified and its ST package remains `eligible_for_training=false`.

## 8. Acceptance and rollback

M2 can be marked complete only when all applicable conditions hold:

- [ ] Source bytes, provenance and use rights are frozen and verified.
- [ ] Exact haplotype, isoform, sequence, phasing and cellular context are qualified.
- [ ] Phosphorylation endpoint, controls, time and measurement error are explicit.
- [ ] Compatible longitudinal cellular evidence exists, or the result is explicitly activity-only.
- [ ] Proliferation/death are not claimed from an unidentifiable net-growth slope.
- [ ] Variant/batch/replicate leakage tests pass on the real split.
- [ ] All required controls are compared on identical held-out rows.
- [ ] Proper predictive score, clustered uncertainty and interval calibration are reported.
- [ ] Structure utility is claimed only if preregistered useful gain is supported; otherwise sequence/context remains the baseline.
- [ ] Computational SBC checks, if performed, are labeled synthetic and not biological validation.
- [ ] Only the supported arrow is replaced; tissue and MRI modes remain blocked.
- [ ] Original source, M0/M1 sealed artifacts and historical receipts remain unchanged.

Any failed check returns `unqualified` or `qualified_activity_endpoint_only` with an explicit reason. Rollback means retaining the current M1 scenario and its `assumed_scenario` label—not fitting harder, imputing a missing assay or silently changing the acceptance metric.

## 9. Immediate next action

Perform **Q0/Q1 only** in the next implementation turn: inventory the primary article/supplement and accession metadata, confirm use rights, and construct the exact V777L haplotype/context ledger. Do not fit a model during that turn. If the source package lacks aligned longitudinal measurements or exact sequence/context, stop at the documented gap and retain M1 unchanged.

The first useful acquisition target is not more folds. It is a **matched, replicate-level MCF10A V777L/control dataset containing pY1248, total HER2, viable-cell time courses and, if separate death rates are desired, an apoptosis/death time course in the same declared context**.
