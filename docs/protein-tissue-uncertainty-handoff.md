# Folded proteins → tissue visualization with uncertainty

Research and implementation-model handoff, 13 December 2026. **Planning only: no implementation, training, folding, source-data modification or model-test execution was performed for this document.**

Read the [preceding MRI-aligned synthetic ST handoff](spatial-mri-synthetic-st-handoff.md) first. This document advances that implementation rather than restarting the earlier nine-agent program. All paths below are relative to the outer workspace `C:/Users/radur/Desktop/onkorag` unless explicitly described as package-relative. The Git root is `src/onkorag`; its reviewed HEAD is `6dc46be` (`Add MRI-aligned synthetic spatial transcriptomics`). Its working tree was clean before this document was added.

## 1. Decision: implement a narrow, inspectable bridge

The next deliverable should be a **structure-linked tissue scenario explorer**, followed by an independently evaluated molecular-to-cellular calibration experiment. It should connect actual cached structures to explicit molecular hypotheses, propagate those hypotheses through a small tissue-state model, and display uncertainty on the existing MRI geometry. It must make missing biological links visible instead of turning confidence scores into tissue effects.

Use this chain:

```text
Exact sequence / isoform / molecular context
  → predicted or experimental structure evidence
  → assay-specific molecular function distribution, if calibrated
  → cell-state / behavior model, if supported in that context
  → coarse tissue-state fields and regional summaries
  → tissue visualization on unchanged measured MRI
  → optional acquisition-specific synthetic MRI in a later stage
```

Every arrow is a separate model with its own evidence, units, domain and uncertainty. A fold does not establish protein abundance, activity, cell location, tissue packing, or MRI contrast. A scenario can exercise the entire computational chain using explicitly authored assumptions; it does not establish that chain in this person.

**First target: ERBB2, conditional on artifact and assay audit.** It appears in the current structure index and the synthetic ST reference panel, and has relevant functional literature. Start with one target, one assay endpoint and one cellular context. Do not select a convenient mutation just because a structure looks dramatic. If no exact compatible WT/mutant pair or assay exists, finish the evidence explorer and a clearly assumed scenario; mark functional calibration blocked. Do not borrow another patient's genotype or invent one for `ISPY1_1002`.

## 2. Current state and concrete integration gaps

The preceding handoff reports 204 passing tests; those are historical results, not tests rerun here. Code and selected metadata were inspected in this review.

| Existing component | Reuse | Gap to address |
|---|---|---|
| `workflows/ispy1_synthetic_st.py` | Immutable MRI/mask inputs, physical coordinates, supported synthetic spots, sealed artifacts and overlay conventions | RNA is simulated; no allele assay, real tissue composition, patient-specific structure effect or biological calibration |
| `integrations/spatial_proteome.py` | Exact-context identity, inventory ledger, unavailable states, structure/abundance separation | Current `structure_features` mostly describes inventory and confidence; it is not a functional predictor |
| `imaging/fold_features.py` | Candidate geometric descriptors such as local exposure/contact environment | Validate coordinate/residue mapping, units and rotation/translation invariance; do not infer activity from descriptors without assays |
| `integrations/spatial_proteome.py::structure_qc` | Useful initial checks | C-alpha proximity and declared flags are not full atomistic chemical validation; missing context does not become known from a passing schema |
| `model/spatial_mri_model.py` | Existing baseline/gating patterns | `map_artifact` hardcodes `rna_alt_fraction`; tissue fractions/rates require a new typed artifact, not relabeling this endpoint |
| `model/spatial_mri_model.py::mixture_prediction` | Small allele-fraction fixture | Concatenates all draws, so unequal per-transform draw counts change implicit weights; unsuitable as a general hierarchical UQ engine without explicit weights |
| `imaging/spatial_mri_registration.py` | Physical support and coordinate contracts | Spread across arbitrary transforms is sensitivity, not empirically calibrated registration uncertainty |
| `imaging/spatial_mri_physics.py` | Dimensioned analytic/transport fixtures | Not a calibrated observation model for this acquired DCE scan |
| `workflows/spatial_mri.py` | Sealing, dependencies, export/reimport | Extend to joint tissue draws, schema versions and mode decisions |
| `workflows/structure_tissue_coupling.py` | Historical display only | Uses sigmoid expression/enrichment multiplied by pLDDT, with arbitrary missing-value factors; exclude this score from the new functional and tissue model |

The inspected `experiments/protein-structures/index.json` contains 31 entries, including ERBB2, PIK3CA and TP53. Entries for those targets have null mutation labels. An entry label is not sufficient to classify a sequence as WT. Multiple job IDs are not necessarily independent ensembles. The legacy `experiments/fold-cache/index.json` also has 31 rows, but those are not automatically qualified exact-context entries for the new adapter. Actual CIF sequence/context/QC must be audited before reuse. No new artifact validity is claimed here.

The inspected I-SPY1 fixture manifest retains `observed_transcriptomes=0`, `eligible_for_training=false`, `clinical_release=false` and sealed artifact digest `dd167d0cf780630ddb812de7304b20105c669a19592252a77d481331c7f333b8`. No molecular observation of that patient is supplied by this review.

### A spatial-scale constraint that matters now

The fixture uses 1 mm transport voxels, 4 mm spot spacing and approximately 57.22 s of simulated transport at oxygen diffusivity 1,500 µm²/s. The free-diffusion distance in one axis is `sqrt(2 D t) ≈ 414 µm`; the 3D RMS distance is about 718 µm. These illustrative calculations ignore sources/reactions, but show why the existing grid/time choice cannot establish resolved micron-scale oxygen niches. A stable numerical step is not evidence that a relevant biological gradient is resolved. Preserve these as coarse scenario fields; require spatial/time convergence and parameter evidence before finer claims. Do not render cells as if they were measured at this resolution.

## 3. Research synthesis and consequences for the design

### Structure is informative, but function needs an endpoint

[Boltz-2's official repository](https://github.com/jwohlwend/boltz) describes biomolecular structure and supported affinity predictions, with MIT code/weights. Its confidence and affinity fields are not interchangeable with functional activity or protein abundance. Retain the output convention and exact checkpoint. A repeated fold is a model sample, not automatically a sample from the physical equilibrium ensemble or a calibrated posterior over functional effects.

[BioEmu, Science 2025](https://pubmed.ncbi.nlm.nih.gov/40638710/) specifically targets approximate protein equilibrium ensembles. This makes it a relevant later comparison if conformational populations become the question, but does not confer that interpretation on Boltz seeds or guarantee support for a full membrane receptor/complex. Do not introduce it as a new dependency in the first milestone.

[ProteinGym, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/cac723e5ff29f65e3fcbb0739ae91bee-Abstract-Datasets_and_Benchmarks.html) supports broad mutation-effect benchmarking. Its assay readouts have different biological meanings. Fitness, reporter abundance, binding and catalytic rate must not be pooled into one universal numerical target. Freeze the actual release and assay definitions when selecting data.

[MoCHI, Genome Biology 2024](https://link.springer.com/article/10.1186/s13059-024-03444-y) illustrates interpretable genotype–phenotype models fitted to measured mutational assays. It motivates fitting an explicit measurement model between latent function and assay output, rather than inventing a linear fold-score→growth conversion. It does not provide an already calibrated tissue bridge for this repository.

### A defensible ERBB2 pilot needs context

[Bose et al., Cancer Discovery 2013](https://pubmed.ncbi.nlm.nih.gov/23220880/) studied functional effects of HER2 mutations in amplification-negative breast cancer. [Computational and functional analyses of HER2 mutations, Cancer Research 2023](https://aacrjournals.org/cancerres/article/83/9/1531/726061/Computational-and-Functional-Analyses-of-HER2) connects particular mutations to mechanisms including dimerization and cellular assays. These are candidates for selecting experimentally grounded endpoints, not evidence that every ERBB2 mutation acts through the same mechanism.

Consequences: distinguish receptor abundance, phosphorylation/signaling, dimerization/partner context and proliferation. An isolated monomer may omit the relevant interface; a kinase-domain fold may omit an extracellular mechanism. A Ba/F3 proliferation assay does not directly calibrate breast-tumor growth rates. No target-specific quantitative effect is adopted until the underlying assay, controls and uncertainties are extracted and reviewed.

### Cell behavior, not atomic packing, connects to tissue

[PhysiCell, PLOS Computational Biology 2018](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005991) separates microenvironment transport, cell mechanics and cellular processes. [PhysiBoSS 2.0, npj Systems Biology and Applications 2023](https://www.nature.com/articles/s41540-023-00314-4) provides a precedent for connecting intracellular signaling models to cell-agent behavior. Neither supplies universal parameters taking Boltz structures to human tissue.

Use a small compartment/phenotype model first. Add an agent-based model only when cell-level morphology, mechanics, spatial interactions and calibration data justify it. Starting with a detailed simulator would multiply unidentifiable assumptions. Conversely, an aggregate viable-cell fraction model cannot claim to reconstruct ducts, nuclei, collagen organization or cell packing.

[The single-cell pathology landscape of breast cancer, Nature 2020](https://www.nature.com/articles/s41586-019-1876-x) and [imaging mass cytometry with multiplatform genomics, 2020](https://pubmed.ncbi.nlm.nih.gov/35122013/) provide precedents for spatial protein/cellular measurements. Such data can supervise intermediate cell-state/composition quantities. They must not be assumed registered to the I-SPY1 individual, or to measure mutant-protein abundance just because they measure a total-protein marker. This search establishes component-validation candidates, not a fully matched fold–function–tissue–MRI dataset.

### Uncertainty must include uncertainty about the bridge itself

[Raue et al., Bioinformatics 2009](https://academic.oup.com/bioinformatics/article/25/15/1923/213246) motivates testing parameter identifiability rather than assuming a fitted curve determines mechanisms. [Brynjarsdóttir and O'Hagan, Inverse Problems 2014](https://iopscience.iop.org/article/10.1088/0266-5611/30/11/114007) shows why neglected model discrepancy can yield biased, overconfident physical parameter inference. A very flexible discrepancy term can itself confound parameters; it must be constrained and tested, not used to erase every mismatch.

[Simulation-based calibration, Talts et al. 2018](https://arxiv.org/abs/1804.06788) tests Bayesian inference under its assumed generative model. Passing it does not validate the assumptions in humans. Use it alongside held-out assay prediction, model discrepancy/sensitivity checks and independent tissue measurements.

[Physics-constrained MRI, IEEE Signal Processing Magazine 2020](https://pubmed.ncbi.nlm.nih.gov/33746469/) supports a separate acquisition-aware observation operator. A good MRI reconstruction cannot establish a unique cellular or molecular cause. The first visualization should overlay simulated tissue states on the unchanged measured scan, not recolor the scan and claim a predicted measured DCE response.

### AlphaGenome remains a separate regulatory branch

The [current official AlphaGenome README](https://github.com/google-deepmind/alphagenome/blob/main/README.md) distinguishes v1/v2 and restricts training from outputs except expressly permitted uses/artifacts. Keep the existing artifact-specific permission gate. A regulatory output can inform a qualified RNA hypothesis; it does not establish protein concentration, phosphorylation or kinetics. Do not block the first structure/UQ explorer on a new AlphaGenome integration, and do not claim a two-teacher learned bridge without permitted, independently evaluated teacher use.

## 4. Explicit modes and what each may claim

| Mode | Can run with current evidence? | Allowed output |
|---|---|---|
| `evidence_explorer` | Yes, after actual structure-file audit | Cached structure and provenance linked to a synthetic gene-expression region; no function/tissue effect estimate |
| `assumed_scenario` | Yes, with declared assumptions and numerical validation | Synthetic tissue-state trajectories and sensitivity/predictive ranges conditional on specified inputs; no patient effect |
| `assay_calibrated_component` | Only after compatible assays and held-out evaluation | Distribution for the declared molecular/cellular endpoint in the validated assay domain |
| `validated_tissue_prediction` | No evidence currently establishes eligibility | Tissue endpoint with matched context, independent measurements and calibration |
| `patient_specific_mri_prediction` | Not ready | Requires appropriate patient/lesion/time linkage, physical parameters, acquisition and external validation |

M0/M1 below are legitimate progress without paired patient assays. They do not promote the latter two modes. Preserve `eligible_for_training=false` on the existing fixture. Construct separate explicitly synthetic numerical fixtures if an inference algorithm needs simulation-based tests; do not use the I-SPY1-derived fixture as empirical training truth.

## 5. Proposed model: keep the uncertain interfaces explicit

Let `S` denote structure evidence and context, `a` an assay-specific molecular activity, `b` protein abundance, `c` cellular context, `r` cell transition rates, `z(x,t)` tissue states, `T` coordinate/support uncertainty, and `q` acquisition parameters. A proposed dependency model is:

```text
S + sequence + context → p(a | S, sequence, molecular assay data)
a + b + c             → p(r | a, b, c, cellular assay data)
r + initial tissue + microenvironment → p(z(x,t) | r, transport, model form)
z + T                 → physical-support tissue summaries / visualization
z + q                 → F_MRI(z,q) only with a qualified tissue-to-signal model
```

If evidence for an arrow is absent, mark it unknown. A named scenario may instead supply an authored value/range/prior and show sensitivity. Do not manufacture a posterior by wrapping an arbitrary coefficient in a narrow Gaussian. Protein abundance and activity are separate latent variables; an RNA proxy does not calibrate both. RNA and pathway outputs derived from the same assay are not independent evidence.

For an initial molecular model, prefer a small hierarchical regression or mechanistic assay model over a large neural network. Predict a defined endpoint such as normalized signaling readout, with batch/assay controls and uncertainty. If a positive activity ratio is appropriate, a log link is reasonable, but no universal log2-effect semantics are assumed. Compare sequence/variant identity alone with matched structure features. A sigmoid is only a calibrated probability when fitted and validated for a specific binary endpoint.

For an initial tissue scenario, use a small closed-volume compartment model with viable tumor, necrotic material and remaining tissue fractions. Example design, not an identified biological law:

```text
v + n + h = 1
dv/dt = k_prolif(a,b,c,oxygen) * v * h - k_death(c,oxygen) * v
dn/dt = k_death(c,oxygen) * v - k_clear * n
dh/dt = -k_prolif(a,b,c,oxygen) * v * h + k_clear * n
```

Rates have units of inverse time; fractions are dimensionless. Nonnegative rates make the continuous simplex invariant. Specify a positivity-preserving numerical method and source/sink interpretation. Here `h` is an abstract remaining-capacity compartment, not a measured healthy-cell count; necrotic clearance returns capacity. This is a fixed-domain occupancy scenario, not a growing tumor-volume prediction or cell-mass conservation law. Do not claim physical volume growth by changing fractions within the fixed annotated mask. All molecular-to-rate functions and baseline priors need an evidence or authored-scenario receipt.

Keep the transport clock and cell-behavior clock distinct; seconds of oxygen evolution are not days of growth. Add spatial mechanics/free boundaries only in a later model with appropriate units, boundary conditions and validation. Decide whether coefficients/priors are shared across regions or heterogeneous; pixelwise independent rates are not a default.

## 6. Uncertainty specification

### Represent each source with its proper meaning

| Source | First implementation | Interpretation limit |
|---|---|---|
| Sequence/isoform/phasing/context | Explicit alternatives and unavailable states | Equal weighting is an assumption, not measured prevalence |
| Structure prediction | Multiple qualified structures; per-residue confidence/PAE separate | Fold dispersion is not thermodynamic occupancy or calibrated error |
| Molecular functional effect | Assay likelihood + calibrated model uncertainty, or labeled assumed ranges | pLDDT is not an activity error bar |
| Abundance and cell context | Measured assay model where possible; otherwise scenario ranges | No absolute protein amounts from RNA alone |
| Tissue model parameters | Joint draws with correlations; alternative model forms | Independent parameter noise can create impossible biology |
| Geometry/support | Validated uncertainty model, or named perturbation sensitivity | Synthetic spot coordinates themselves are deterministic given the fixture; no fabricated measured-section registration |
| Observation | Assay/count or scanner-specific noise, only for the corresponding endpoint | Process variation and measurement noise are distinct |
| Numerical approximation | Solver/mesh/time convergence and Monte Carlo error | Numerical error is not biological variation |
| Model discrepancy/OOD | Explicit alternate models, constrained discrepancy and unsupported domains | Unknown model error is not exhausted by seed variation |

For posterior-qualified inputs, propagate **joint** draws through the entire chain. For scenario inputs, call the result a scenario distribution or range. Record which parameters are sampled, their source and units, dependence structure, model-form identifier, seed and weighting semantics.

Do not silently treat every structure or transform as equiprobable. Equal weights may be a disclosed sensitivity convention. Store normalized `draw_weight` and distinguish integration weights from replicated records. Repeated copies of an existing draw must split its previous weight; duplicated computation cannot increase evidence or narrow uncertainty. For importance/MCMC sampling record effective sample size and diagnostics appropriate to the sampler.

Use nested sampling when separating observation noise from latent uncertainty. For a declared uncertain variable `Theta`, the law of total variance is:

```text
Var(Y | evidence) = E_Theta[Var(Y | Theta,evidence)]
                   + Var_Theta(E[Y | Theta,evidence]).
```

This gives a decomposition for that conditioning choice, not a unique causal attribution to every source. Correlated parameter groups require conditional analyses or methods that support dependence; ordinary independent-input Sobol indices must not be used indiscriminately. Report sensitivity/interaction effects and their Monte Carlo error separately from causal effects.

Start with 90% pointwise intervals as a configurable display convention, not a calibrated guarantee. Include `interval_kind` (`scenario_range`, `prior_predictive`, `posterior_credible`, `predictive_observation`) and `interval_target`. Pointwise 90% coverage is not simultaneous 90% coverage of the entire map. For a region, compute each draw's volume-weighted regional statistic first and then summarize across draws; do not average pixel interval endpoints. Exceedance maps such as `P(v > threshold)` require declared weights and must say “under this scenario/model” until empirically calibrated.

A posterior mean can depict a spatial configuration that none of the draws exhibits. Alongside mean/interval-width maps, show at least one reproducibly selected actual joint realization. Render unsupported regions distinctly from zero and from high uncertainty. More Monte Carlo draws reduce integration error; they do not justify narrower underlying biological uncertainty.

## 7. Implementation sequence and required artifacts

### M0 — Audit structures and add an evidence explorer

1. Read the current index and cache; resolve source paths and compare hashes. Extract actual sequence, residue numbering, chains, represented domains, ligands, PTMs, MSA/template/checkpoint metadata. Unknown metadata stays unknown. Retain partial structures for explicitly supported local features; do not globally claim full-length validity.
2. Audit ERBB2 candidates first. Do not trust null mutation labels or use highest pLDDT to select a “biological winner.” Compare metadata/identical coordinate hashes before calling jobs independent samples. Produce a complete ledger including missing and excluded files.
3. Join synthetic region → gene/transcript hypothesis → protein atlas entry through explicit reference-transfer links. The join must state `patient_genotype_verified=false`, `protein_presence=unknown` or `inferred_from_synthetic_rna`, as appropriate. Never call it a measured patient protein.
4. Export an offline inspectable view with measured MRI background, synthetic-region selection and an actual qualified structure asset/reference. Provide a clear unavailable state if none qualifies. Reuse existing viewers if available; a local static report plus structure asset is acceptable before full frontend integration.

Deliver: `structure-audit.json`, `region-protein-links.json`, local preview/report and a dependency receipt. M0 should work without new folds, training or provider calls.

### M1 — Implement a tissue scenario with propagated uncertainty

1. Add the small tissue-state model above, an explicit parameter/scenario file and a named molecular perturbation input. A scenario input must not masquerade as an effect inferred from the displayed fold.
2. Run baseline and perturbed scenarios using paired joint draws/common random numbers for comparison. Shared seeds improve comparison precision but add no biological evidence. Preserve baseline spatial composition/support and a declared initialization; record that these are synthetic.
3. Implement weighted joint-draw propagation, regional summaries, coverage/abstention, and sensitivity to at least activity, abundance, cell-context and model-form assumptions. Do not add independent noise at every voxel merely to make an uncertainty picture.
4. Produce `tissue-ensemble.npz` or chunked equivalent, `tissue-summary.json`, `uncertainty-ledger.json`, `sensitivity.json`, `scenario.json`, `manifest.json`, and side-by-side MRI overlays for mean, interval width and a joint sample. Document computational budget and convergence. Store compact region/state draws before considering dense full-proteome tensors.
5. Keep original MRI/mask and sealed ST package unchanged. Write to a new versioned directory such as `experiments/protein-tissue-bridge/ISPY1_1002/<config-hash>/`.

M1 success is a tested scenario explorer, not calibrated protein-driven tissue prediction. Absence of molecular assay data must not prevent transparent scenario software, but must prevent an inferred-effect label.

### M2 — Calibrate one molecular-to-cellular link

1. Extract candidate ERBB2 assay metadata from the cited papers/supplements or a qualified benchmark: exact variants, sequence/domain, cell line, expression/partner context, endpoint, time, controls, replicate structure, raw/processed data and use rights. This review did not download or qualify those datasets.
2. Choose one endpoint and freeze train/calibration/test partitions. Keep replicate wells together; prevent variant/assay leakage. Hold out assay batches/cell contexts separately from variants to distinguish interpolation from transfer. If training data are too small, use a simple baseline and label the result exploratory.
3. Compare sequence/variant/context baseline, structure-augmented model, shuffled structure, confidence-only and missingness-only controls on identical examples. Train on allowed measured assay data, not the MRI-aligned synthetic ST artifact.
4. Map a molecular endpoint to a cell-behavior rate only with a compatible time-course/cellular assay. Otherwise return an activity endpoint and leave the rate mapping an assumption. Cell culture effects do not automatically transport into human tissue.
5. Replace only the supported scenario arrow with calibrated inference. Export model/assay-domain and calibration receipts; propagate remaining uncalibrated arrows as assumptions. Do not upgrade the entire bridge when only one component qualifies.

### M3 — Validate tissue states, then consider MRI forward prediction

Acquire or identify same-context spatial protein/pathology endpoints and longitudinal/regional observations appropriate to the tissue model. Evaluate viable/necrotic fraction, density or another exact tissue endpoint at comparable physical support. Linkage to MRI must establish lesion, time and geometry rather than just patient name. If these are unavailable, report the gap.

Only then consider richer mechanics/PhysiCell or a qualified tissue→MRI likelihood. Retain a separate acquisition model and model discrepancy. High image similarity to the scan used to initialize geometry is not independent validation. No morphology/histology claim is permitted from the coarse occupancy model alone.

## 8. Suggested code ownership and interfaces

New files are proposals, not existing implementations:

| Proposed file under `src/onkorag` | Responsibility |
|---|---|
| `integrations/protein_function_evidence.py` | Qualified assay records, structure features, endpoint/domain gates; reuse `spatial_proteome` identity |
| `model/protein_tissue_bridge.py` | Small functional/cellular interface and tissue compartment dynamics |
| `model/protein_tissue_uncertainty.py` | Weighted joint draws, conditional uncertainty, regional summaries, numerical diagnostics |
| `rendering/protein_tissue_view.py` | Evidence explorer and uncertainty overlays with existing coordinate conventions |
| `workflows/protein_tissue_bridge.py` | Offline CLI, immutable inputs, modes, sealing and exports |

Keep changes localized; do not rewrite the synthetic generator to manufacture a protein effect. Version any extension to common contracts. In particular, do not broaden the allele-specific `map_artifact` by silently changing its field meanings.

Minimum new tissue artifact fields:

```text
schema_version, mode, endpoint, units, time_value/time_unit
source_mri/mask/ST_hashes, region_support/frame/affine
protein_sequence/context/structure_hashes, linkage_origin
functional_assay/model/domain_receipts, parameter_source_ledger
state_names, joint_draw_ids, normalized_draw_weights, dependence/model_form_ids
estimate, interval_bounds/level/kind/target, regional_statistic_definition
supported_mask, unavailable_reasons, OOD_flags, effective_resolution
numerical_error/MC_diagnostics, source_observation_origins
clinical_release=false, biological_validation_status
```

Use `tissue_viable_fraction`, `tissue_necrotic_fraction`, or a named rate endpoint, not `mutation_expression`. For a simulated protein readout, use relative units or explicit assumed concentration units; never label it measured abundance. Separate a path of evidence links from a calibrated causal pathway.

## 9. Acceptance tests the implementation must pass

These are future requirements, not results from this planning turn. Suggested new suites: `tests/test_protein_function_evidence.py`, `tests/test_protein_tissue_bridge.py`, `tests/test_protein_tissue_uncertainty.py`, `tests/test_protein_tissue_view.py`.

| ID | Test | Required outcome |
|---|---|---|
| PT-01 | Wrong sequence/residue, isoform, chain or molecular context | Reject exact reuse or retain explicitly partial/unknown status; no WT assignment from null mutation label |
| PT-02 | Duplicate jobs/structures | Preserve provenance but no invented independent evidence or increased ensemble sample count |
| PT-03 | Rigidly rotate/translate structure coordinates | Geometric features unchanged to declared numerical tolerance; no dependence on CIF origin |
| PT-04 | Change only pLDDT or legacy coupling score | No direct deterministic activity, abundance or tissue-growth change; calibrated error-model use needs its own evidence |
| PT-05 | Unrelated reference structure joined to I-SPY1 geometry | Remains reference/synthetic linkage, never patient-specific molecular observation |
| PT-06 | No assay or unsupported endpoint/cell context | Scenario still available with assumptions; functional/tissue prediction mode refuses promotion |
| PT-07 | Zero rates and arbitrary valid initial fractions | State constant; fractions remain nonnegative and sum to one within 1e-8 on float64 fixture |
| PT-08 | Death-only fixture with zero proliferation/clearance | Matches `v(t)=v0*exp(-k*t)`, `n(t)=n0+v0-v(t)`, constant h; convergence against analytic result |
| PT-09 | Nonnegative random rates and reduced solver step | Positivity/simplex invariance and convergent solution; instability is rejected, not hidden by post-hoc clipping |
| PT-10 | Seconds/day and mm/µm mismatch; different transport/cell clocks | Explicit conversion or rejection; no silently accelerated cell dynamics |
| PT-11 | Null functional perturbation with identical paired draws | Zero change in tissue summaries to numerical tolerance |
| PT-12 | Two distinct activity/abundance combinations giving same downstream rate | Nonidentifiability retained; matching tissue fit cannot establish unique molecular values |
| PT-13 | Known two-component mixture with unequal weights | Correct weighted mean/quantiles; doubling stored copies while splitting their weights leaves results unchanged |
| PT-14 | Correlated joint draws vs deliberately independent resampling | Preserve valid joint dependence; warn/reject unsupported independent decomposition |
| PT-15 | More Monte Carlo draws from the same distribution | MC error reduces, biological interval converges rather than spuriously shrinking as 1/sqrt(N) |
| PT-16 | Known latent/noise hierarchy | Conditional variance decomposition matches independent calculation within preregistered MC error |
| PT-17 | Region with nonuniform physical weights | Summarize per-draw weighted regions; do not average voxel interval bounds |
| PT-18 | Explicit scenario weights and arbitrary fold seeds | Scenario/sensitivity labels retained; cannot emit calibrated posterior or equilibrium-population claim |
| PT-19 | Latent interval vs noisy independent assay readout | Predictive scoring accounts for reference depth/error; observed ratios not treated as exact latent truth |
| PT-20 | Small generative inference fixture | SBC ranks and posterior predictive checks within preregistered Monte Carlo envelopes; no claim of biological validation |
| PT-21 | Different model forms and discrepant calibration cases | Report disagreement and OOD; do not suppress uncertainty by selecting best-fitting form on test data |
| PT-22 | Same map at multiple display resolutions | Estimates/intervals/support unchanged; original MRI scatter-axis convention preserved |
| PT-23 | Zero, unavailable, prior-only and broad uncertainty regions | Visually and structurally distinct; 90% pointwise intervals not labeled whole-map coverage |
| PT-24 | Interrupted/resumed export and changed dependency/context | Deterministic replay or declared stochastic tolerance; stale cache invalidates; source hashes unchanged |
| PT-25 | Sequence-only vs structure-augmented held-out assay models | Report proper predictive score/calibration and clustered uncertainty; no benefit claim without prespecified useful gain |
| PT-26 | Folded structure present but functional arrow unqualified | Viewer shows missing arrow and reason; no automatic tissue prediction |

For PT-08/09 preregister the time/rate domain and solver tolerances; start with ≤1e-6 absolute error on the analytic fixture and verify refinement rather than accepting a single step-size result. PT-20 requires posterior inference; if only forward scenario sampling exists, mark it not applicable/not run and test weighted propagation separately. Scientific M2/M3 gates cannot pass through mocked fixtures, no eligible data, or skipped comparisons.

Regression coverage should retain the existing proteome, allele/registration, inference, workflow, physics and `test_ispy1_synthetic_st.py` suites. Run from the outer workspace with its existing environment; inspect fixture requirements first. Record new test execution separately from the prior handoff's 204-test report. Tests and experiment outputs remain outside the nested Git root and need an explicit change inventory.

## 10. Decision gates and implementation-model completion report

**Immediate authorized scope of this handoff:** a specification for the next implementation task. No new deployment, paid GPU run, bulk download or training is executed by this document. The next implementation should complete M0 and M1 using existing local inputs before proposing larger resource use; missing files produce a useful audit and fail-closed output.

| Gate | Evidence required | Result when absent |
|---|---|---|
| Structure linkage | Exact sequence/context, artifact hashes and qualified local structure evidence | Missing/partial structure view, no inferred function |
| Scenario correctness | Typed assumptions, numerical invariants, weighted propagation and honest display | No completed scenario artifact |
| Molecular utility | Independent assay calibration, scope and gain over sequence/context baselines | Exploratory activity hypothesis only |
| Tissue utility | Compatible cellular rates plus independent tissue endpoints and calibration | Assumed tissue scenario only |
| Patient/MRI utility | Matched geometry/time/molecular evidence, acquisition model and external evaluation | No patient-specific prediction claim |

Do not require biological validation to display honest evidence or a labeled synthetic scenario. Do require it before calling a scenario a predictive patient bridge. When uncertainty is dominated by an unmeasured molecular→cell-rate relationship, the next useful experiment is a matched functional/cellular assay, not thousands more folds.

The implementation-model handoff back must include: changed files; exact input and output hashes; audit of cached structures; one working evidence/scenario example with artifact links; explicit unknown arrows; UQ assumptions/weights/diagnostics; tested numerical and biological claims separately; exact commands/results; resource use; unresolved data requirements; and the smallest next experiment likely to resolve the dominant uncertainty. Preserve the previous fixture and its historical receipts unchanged.
