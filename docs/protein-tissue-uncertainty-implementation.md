# Protein → tissue uncertainty explorer: M0/M1 implementation handoff

Implementation record, 13 December 2026. This document reports the completed **M0 structure audit/evidence explorer** and **M1 assumed tissue scenario with uncertainty propagation** requested by [the planning handoff](protein-tissue-uncertainty-handoff.md). It is not a biological validation report or a clinical product claim.

## 1. Outcome and boundaries

Implemented a local, offline, resumable workflow joining:

```text
Audited cached ERBB2 structure predictions
  → explicit reference-transfer links to synthetic ERBB2-positive regions
  → authored activity, abundance and cell-context inputs
  → alternative authored cell-rate functions
  → fixed-domain viable/necrotic/remaining tissue fractions
  → joint scenario draws and regional physical-weighted summaries
  → overlays on the unchanged measured MRI
```

The three structures are **cached predictions**, not experimental patient structures. The spatial RNA is **synthetic**, not a measured patient transcriptome. The tissue states are an **authored numerical scenario**, not a patient prediction or a measured protein effect. Patient genotype is unverified; protein presence is only inferred from synthetic RNA. Protein abundance, molecular activity and cell-rate effects remain unknown.

- Mode: `assumed_scenario`, with M0 `evidence_explorer` artifacts included.
- Functional calibration: `blocked_no_qualified_assay`.
- `observed_transcriptomes=0`, `measured_patient_protein=false`, `eligible_for_training=false`.
- `biological_validation_status=not_run`, `clinical_release=false`.
- No new folding, training, GPU job, provider call, bulk download, deployment or source-data modification.
- No SBC, posterior inference, posterior/equilibrium-ensemble claim, held-out assay comparison or biological/clinical validation was run.
- M2/M3 are not implemented or promoted. The dominant unresolved link is **molecular activity → cell-transition rate**, together with unmeasured abundance and cellular context.
- No Git commit was requested or created. The starting HEAD remained `6dc46bebece3db76f98d94024bd9c8fe75ef4c18`.

All paths below are relative to `C:/Users/radur/Desktop/onkorag` unless explicitly described as package-relative. The nested Git root is `src/onkorag`; outer `tests/` and `experiments/` remain outside it. The planning document was not modified.

## 2. Changed files

### Package code under `src/onkorag/`

| File | Responsibility | SHA-256 |
|---|---|---|
| `integrations/protein_function_evidence.py` | Complete index ledger, actual CIF parsing, file/sequence/coordinate hashes, QC and unknown context, rigid-motion-invariant CA descriptors, fail-closed functional modes, reference-transfer region links | `8d08afaeee492f57e7e5b8c613f0c7cbcff1cae7ccdf19d5318f7e787f8e79f4` |
| `model/protein_tissue_bridge.py` | Explicit seconds/day conversion, separate activity/abundance/context inputs, two authored rate functions, fixed-domain three-compartment ODE, RK4 and invariant rejection | `7771cb0dbb31b0888852d88691aef2c06bcd3fc7906fd491e92cfe18bca07074` |
| `model/protein_tissue_uncertainty.py` | Weighted draws, quantiles, duplicate-group-aware ESS, regional physical weighting, conditional variance identity, paired deltas and associations | `72c2b707483cc749f3a68d0d40812e7f41888b8ac911489cbadbfd9d054dac77` |
| `rendering/protein_tissue_view.py` | Actual CA views, unchanged-MRI region link, mean/scenario-width/actual-joint-realization maps, paired comparison and offline HTML | `4e3d190f12f0b039ca5f4a6becc51966d2ab814ff885c9b11a61a88994579333` |
| `workflows/protein_tissue_bridge.py` | M0/M1 CLI, config identity, sealed exports, deterministic resume, dependency verification and numerical diagnostics | `f2e52375a150ae842d3c7f4a8323ce72eb878c272e3dc584f39cfcc8b2e186b2` |

### Outer-workspace inputs and tests

| File | Purpose | SHA-256 |
|---|---|---|
| `experiments/protein-tissue-bridge/scenario.json` | Authored 64-draw paired sensitivity scenario | `d3ab61a1613fca3c42fab1de5d64331d99036b191a01a38629fd1e2a11929976` |
| `tests/test_protein_function_evidence.py` | 5 structure/linkage/mode tests | `5af2bd3674cba1184c91518fb8403dca550d33305279d3034caa87f1abb2f052` |
| `tests/test_protein_tissue_bridge.py` | 8 units/ODE/pairing/invariant tests | `a5c2996d9ceffe3641510f2c16b88a0e010218befeba06b639cf9fede74e1eda` |
| `tests/test_protein_tissue_uncertainty.py` | 7 weighted-propagation/diagnostic tests | `a17b5764e5028cb51097474b50ced9210dee658c65102f8c3e5184e6eb4a46e7` |
| `tests/test_protein_tissue_view.py` | 3 projection/render/export/resume/stale-dependency tests | `0efe0f3ec3bf0fcf9741578ace7ac43dc3084ec65cf2bf64d1d272b92fe1b0dc` |

The legacy sigmoid-expression/pLDDT coupling is not used by the new rate or tissue model. The existing allele-specific MRI map contract was not broadened or relabeled.

## 3. M0 structure audit

The actual target CIF files were parsed with Gemmi. Index declarations were not treated as sequence or context verification. All 31 indexed CIF paths were present; non-target entries are retained in the complete ledger with their file hashes and `excluded_non_target` status. The three ERBB2 candidates received detailed sequence, coordinate, sidecar and context audits.

All three have one represented polymer chain A, **1,255 actual observed residues and 1,255 CA coordinates**, despite the index length of 1,241. They are eligible for **reference viewing only** under sequence/CA-geometry QC; this is not full atomistic chemical validation. Their actual observed sequences differ, and null mutation labels do not identify WT.

| Job | CIF SHA-256 | Observed-sequence SHA-256 | Float64-CA-coordinate SHA-256 | Mean CA B-factor / confidence |
|---|---|---|---|---|
| `0bab4e98f16890d9d7e56494` | `d18ced421b0cac0722e65c144a619641c4123b3922aefd8ec11bab47d364010a` | `2ff7f7cd287950e4eb1dc6b791e24cf51e446774dfa26dc94aa1e727d9b1b73c` | `db648488f434925a2b647603930e07f8b597b1302b25ad22d1c2433bf1dbebd6` | `64.68399522485011` |
| `36d5340d6c4e2c12896d9bf7` | `e2e682b5fb5dd6712886629952bbe16bacac1de40f29636ab69fd460de7b138d` | `c89a2c1ddbc5d0434c1135e6267164e48dff68415a355e71f82204c9ff15dfab` | `05a51fe0776f84273c1cf6789a98c824b789a382a77193ae61bcfa5dee6275f0` | `64.76320869324216` |
| `8aaacc2b03e5d8d7520d3e06` | `0f2ca6357759c635b2fa80f73be6f80e1df9bb7377b62864298e4d11dca5a3c8` | `b0f6e0fb0a4f09de4d3a76410e13d1d5139fe7498197272f6d432c11eb5be8cc` | `b1d95f7218d97813e8a5faca1367b355d85308adf4331971bc224d53de72a850` | `65.0182996301537` |

- Three distinct coordinate sets; no exact duplicate-coordinate group among ERBB2 candidates.
- The processed manifest reports `msa_id=-1`, no interfaces and no templates. Ligands, cofactors, PTMs, isoform and exact checkpoint are unknown; hparams alone do not identify an exact checkpoint. Exact molecular-context qualification is false.
- The first candidate in index order is the display selection. Confidence was not used to select a biological winner.
- Distinct jobs are not a thermodynamic equilibrium ensemble or calibrated posterior.
- CA radius of gyration, pairwise-distance and local-neighbor descriptors are invariant to rigid rotation/translation within numerical tolerance. They do not produce activity, abundance or tissue effects.
- Confidence, PAE and pLDDT sidecars are inventoried with hashes, shapes and dtypes. pLDDT is not a functional error bar.
- A qualified assay/held-out endpoint is required for functional calibration. Validated tissue and patient-MRI modes fail closed without independent evidence.

### Synthetic-region linkage

The source ST artifact reimports successfully. ERBB2 selection uses supported synthetic spots with tumour fraction ≥ 0.5 and positive synthetic ERBB2 count. This yields **84 linked spots**; 12 fall within the selected display slab/support convention. Every link records its synthetic origin, native crop voxel, world RAS coordinates and synthetic count. All three reference candidates are linked without assigning any one as this patient's protein.

`patient_genotype_verified=false`; `protein_presence=inferred_from_synthetic_rna`; `measured_patient_protein=false`; abundance/function/cell-rate/tissue effects are null. This is a provenance path, not a calibrated causal pathway.

## 4. M1 scenario and numerical model

### Inputs, units and time

- 64 joint draws, seed `20261213`, normalized weight `1/64 = 0.015625` each.
- Activity: authored uniform `[0.75, 1.25]`, relative assumed units.
- Abundance: authored uniform `[0.8, 1.2]`, separate from activity and not calibrated by RNA.
- Cell context: authored uniform `[0.9, 1.1]`, relative assumed units.
- Scalar molecular draws are independent by scenario construction and shared across spots within each joint draw. No independent voxel noise is added.
- Model forms: `multiplicative_v1` and `saturating_v1`, 32 draws each, aggregate weight 0.5 each. These are equal sensitivity alternatives, not biological probabilities.
- Authored baseline proliferation/death/clearance rates: `0.08/0.02/0.01 day^-1`. Oxygen modifiers and saturation scale are declared in `scenario.json`.
- Paired perturbation: activity ×1.25 only on the 84 selected synthetic ERBB2-positive tumour spots; abundance/context ×1. The same joint draws and initial state are used for baseline and perturbation. This is not inferred from a fold.
- Cell behavior evolves for 30 **days**, with RK4 step 0.25 days and outputs at 0, 7.5, 15, 22.5 and 30 days. Seconds of oxygen transport are not reused as days of cell growth; conversions are explicit.

### Fixed-domain tissue occupancy

States are `tissue_viable_fraction`, `tissue_necrotic_fraction` and `tissue_remaining_fraction`, all dimensionless:

```text
v + n + h = 1
dv/dt = proliferation * v * h - death * v
dn/dt = death * v - clearance * n
dh/dt = clearance * n - proliferation * v * h
```

Initial viable/necrotic fractions are deterministic functions of synthetic ST fields, not measured tissue composition. `h` is abstract remaining capacity, not measured healthy-cell count. Clearance returns capacity. The fixed mask does not represent physical tumour-volume growth, cell-mass conservation, resolved cells, duct morphology or histology.

The solver uses fixed-step RK4, validates intermediate and resulting states and rejects instability without post-hoc clipping. The workflow requires refinement before accepting the scenario.

### Regional statistics

All 1,196 supported spots are retained. Region IDs are `surrounding_tissue` and `synthetic_tumour_region` from synthetic tumour fraction ≥ 0.5. Each spot has declared scenario physical weight 64 mm³ (4 mm spacing per axis), not a measured cell volume.

For each time, state and region, the workflow first computes each draw's spot-volume-weighted regional mean, then computes the across-draw mean and 90% pointwise **scenario range**. It does not average pixel interval endpoints. Unsupported areas remain unsupported, not zero. Displayed slab spot count remains 46, matching the source package's verified convention. The map uses MRI transposed to `[j,i]`, scatter `x=i`, `y=j`.

Example at day 30:

| Region / condition | Final viable mean | 90% pointwise scenario range |
|---|---:|---:|
| Surrounding tissue, baseline | 0.1829745873 | [0.1238524579, 0.2839175449] |
| Synthetic tumour region, baseline | 0.0788337154 | [0.0707554508, 0.0918187097] |
| Synthetic tumour region, paired perturbation | 0.0830280534 | [0.0720834166, 0.1009289762] |
| Synthetic tumour region, paired difference | +0.0041943380 | [+0.0012192998, +0.0091102665] |

The surrounding-tissue paired difference is exactly zero. These numbers follow only from the authored equations and inputs; they are not estimated patient outcomes.

Baseline final viable means by model form are 0.2325088787 / 0.1334402959 for multiplicative/saturating in surrounding tissue and 0.0854469372 / 0.0722204935 in the synthetic tumour region. Model-form disagreement is retained rather than selecting a winner. Linear associations are descriptive sensitivity under this scenario, not causal or independent-input Sobol effects. Equal activity × abundance products can be nonidentifiable from downstream tissue output.

## 5. Numerical and uncertainty diagnostics

- Halving the time step to 0.125 days produced maximum absolute final-state change **3.928579683787348e-12**, below the declared 1e-5 tolerance.
- Baseline/perturbed maximum simplex sum error: **1.5543122344752192e-15**.
- Verification checked nonnegative states, joint IDs, normalized weights, support and artifact/source/dependency hashes.
- Final baseline viable weighted-mean standard error: **0.007227130389578015** in surrounding tissue and **0.0009509783429830866** in synthetic tumour region.
- Equal stored weights give `effective_sample_size=64` for this numerical integration. ESS is not biological evidence and does not certify convergence for an arbitrary future weighted sample.
- Duplicate-aware ESS collapses replicated records to original group mass before evaluation; copying a draw while splitting its weight preserves weighted summaries and does not inflate evidence. The test explicitly retains unequal 0.75/0.25 group masses; counting two unequally weighted groups as equal would be incorrect.
- More Monte Carlo draws can reduce numerical integration error; they do not shrink the underlying authored biological range as `1/sqrt(N)` or validate its coverage.
- Conditional variance decomposition is implemented and tested on a small independent latent/noise calculation. The real example has **no observation-noise model**, so no observation/posterior variance decomposition is claimed for it.
- Ranges are pointwise, not simultaneous whole-map coverage. No spatial or biological convergence, calibrated coverage or model-discrepancy bound is established.
- PT-20/SBC and posterior predictive inference are not applicable to this forward-only example and were not run. Numerical unit tests cannot qualify M2/M3 biological gates.

## 6. Inputs and sealed output

### Immutable source receipts

| Input | SHA-256 |
|---|---|
| MRI `data/ispy1-tumor-seg/NIfTI-Files/images_bias-corrected_nifti/ISPY1_1002/ISPY1_1002_DCE_0001_N3.nii.gz` | `f841957a576f271ffa78043acfe42ec6a4d2d404f9d2fd8ee73719e717d8aff4` |
| Mask `data/ispy1-tumor-seg/NIfTI-Files/masks_stv_manual/ISPY1_1002.nii.gz` | `752f3da7f63475c192902f2feb848a569378b49de2287ee2da323f3cfd209a71` |
| Existing ST sealed artifact | `dd167d0cf780630ddb812de7304b20105c669a19592252a77d481331c7f333b8` |
| Existing ST `manifest.json` | `75b6d6c524ff483b9353d7fdf3700800571adf66378c807aeae91d9ca7dcb9c8` |
| Structure index `experiments/protein-structures/index.json` | `cdf48db8acc3d4a67a08b31ac19f6d9bb4340b0f0fe1acabf2aed8e6f3b03cb6` |
| Scenario | `d3ab61a1613fca3c42fab1de5d64331d99036b191a01a38629fd1e2a11929976` |

The existing I-SPY1 ST artifact remains 1,196 spots × 37 genes, with 46 displayed spots and sealed digest unchanged. Its historical receipts and measured MRI/mask inputs were not rewritten.

### New package

Output directory:

```text
experiments/protein-tissue-bridge/ISPY1_1002/9c8df1cf77732b7ef0796a18/
```

- Config hash: `9c8df1cf77732b7ef0796a18`.
- Sealed artifact SHA-256: `452605909f7e1b2f9dd15ab5deda72d48bb43fab8f04f6b5e74eb4b7757faf38`.
- Manifest file SHA-256: `2558e1cd188cc6ae3549ff68b384a0e1a10cf5be2b8e2a9cd6320083830973e9`.
- Canonicalized audit identity SHA-256: `3246659e22cc7c0b8bb5391e9d96c5ca23221710b94bd0037b51b707a2052eb3`.
- Dependency receipt SHA-256: `ab9ada84321864966fa981a9f9e4f556a9e86dfb229f8e08c0ecf6c0eb8a7039`.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `structure-audit.json` | 34,550 | `70f0dc4b220c8580b1ed3958cc6df8e66bd674454a11c2a8ef7f752cd4bf177b` |
| `region-protein-links.json` | 27,406 | `49e3bcc522bb5c6b8bdf2c6f0d200b5c0fb0d73d1025eee2f7c3da4924dcb534` |
| `scenario.json` | 2,767 | `d3ab61a1613fca3c42fab1de5d64331d99036b191a01a38629fd1e2a11929976` |
| `tissue-ensemble.npz` | 12,867,622 | `ed9fa1d17e0b5d4cb861ba4bcca396910715c54b4126cb72437bec80cd6d329f` |
| `tissue-summary.json` | 16,009 | `e33a0bd037e7285cd3550868b1da44cccfde71f0378904d24bee894ee690458d` |
| `uncertainty-ledger.json` | 5,876 | `8888219fc393eb6807793cd209bd469975807f0f40f823bab7cbf5cea3a801e0` |
| `sensitivity.json` | 1,063 | `e70206354b769fd381bc66e047e14e9e37ad11974dda5b9a3b2fa06d065c945a` |
| `report.html` | 13,772 | `b0d39792b192b728adf88287b6cbc280acb1cc2b326628b36c940f7e8f5cb471` |
| `structure-evidence.png` | 328,163 | `16c55bd4e91ffcf81da26f523f9b087905385b11df71c700bcad9a24aed7796f` |
| `mri-region.png` | 309,282 | `11700d8a131d02f8a1d053418d7ff5ae7d3badc1d501719cac25e2414f848faa` |
| `tissue-baseline.png` | 308,435 | `8f49c15b5c06f0944dfac0afd5e6ab308178e87103f9afc7125c179056e10913` |
| `tissue-perturbed.png` | 308,997 | `773f0e709ad7bdd0e7773d6a32af1bf3e04945d7be3f46c4588cb19267078ef5` |
| `tissue-comparison.png` | 283,465 | `233bad756ddbee4c7330642cd04f1452d45e8a626f66f52efd73c8be456ba110` |
| `structures/0bab4e98f16890d9d7e56494.cif` | 865,824 | `d18ced421b0cac0722e65c144a619641c4123b3922aefd8ec11bab47d364010a` |
| `structures/36d5340d6c4e2c12896d9bf7.cif` | 865,661 | `e2e682b5fb5dd6712886629952bbe16bacac1de40f29636ab69fd460de7b138d` |
| `structures/8aaacc2b03e5d8d7520d3e06.cif` | 865,617 | `0f2ca6357759c635b2fa80f73be6f80e1df9bb7377b62864298e4d11dca5a3c8` |

The manifest itself is the 17th exported file and contains all 16 payload hashes plus its own sealed artifact digest. A repeated generation returned `resumed` for every file and reproduced the same artifact digest. Independent `--verify` returned `status=verified`. A changed scenario is rejected as stale rather than silently reused.

The five PNGs were visually inspected after checking file sizes. They retain the unchanged MRI, correct spot-axis convention, synthetic/reference labels and missing-arrow warnings. Means, pointwise widths and a reproducibly selected actual joint realization are separate. Zero values, high uncertainty and unsupported regions are structurally distinct. The tissue comparison shows the authored regional perturbation, not an inferred structure effect.

## 7. Test commands and observed results

Run from the outer workspace using `./.venv/Scripts/python.exe` with `-p no:cacheprovider`.

Focused new acceptance tests:

```bash
./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_protein_function_evidence.py tests/test_protein_tissue_bridge.py tests/test_protein_tissue_uncertainty.py tests/test_protein_tissue_view.py
# 23 passed in 19.21s
```

Real scenario generation, byte-identical resume and independent verification:

```bash
./.venv/Scripts/python.exe -m onkorag.workflows.protein_tissue_bridge --case ISPY1_1002
./.venv/Scripts/python.exe -m onkorag.workflows.protein_tissue_bridge --case ISPY1_1002
./.venv/Scripts/python.exe -m onkorag.workflows.protein_tissue_bridge --verify --output experiments/protein-tissue-bridge/ISPY1_1002/9c8df1cf77732b7ef0796a18
# verified_assumed_scenario; all writes resumed on second generation; verification passed
```

Regression suites:

```bash
./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_spatial_mri_data_contract.py tests/test_spatial_mri_acceptance.py tests/test_spatial_mri_registration.py tests/test_spatial_alleles.py tests/test_spatial_alphagenome_contract.py tests/test_spatial_proteome.py tests/test_spatial_mri_physics.py tests/test_spatial_mri_inference.py tests/test_spatial_mri_workflow.py tests/test_spatial_mri_readiness.py tests/test_ispy1_synthetic_st.py tests/test_protein_function_evidence.py tests/test_protein_tissue_bridge.py tests/test_protein_tissue_uncertainty.py tests/test_protein_tissue_view.py
# 153 passed in 29.05s

./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_spatial_mechanistic.py tests/test_spatial_counts.py tests/test_spatial_transcriptomics.py tests/test_active_spatial_transcriptomics.py tests/test_cbioportal_spatial_transcriptomics.py tests/test_synthetic_mri.py tests/test_structure_tissue_bridge.py tests/test_fold_cache.py
# 61 passed in 37.38s

./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_active_spatial_server.py tests/test_spatial_viewer.py
# 13 passed in 3.08s
```

**Total: 227 passed, zero failures in the final runs.** The 23 new tests are included once in this total. Coverage includes wrong-sequence/chain rejection, WT nonassignment, rigid-motion invariance, no pLDDT-to-function shortcut, reference-transfer labeling, unavailable functional gates, analytic death-only and zero-rate solutions, simplex/refinement/instability, clocks, paired null perturbation, nonidentifiability, unequal/duplicated weights, conditional variance identity, regional weighting, projection/support, joint realization, export/resume and stale-scenario rejection. It does not establish biological utility or pass assay/tissue validation gates.

Development used local CPU Python, NumPy, Gemmi and Matplotlib. Recorded paid API calls, remote GPU jobs, training jobs, folding jobs and large downloads are all zero. No server, live deployment or browser controller was launched for this offline deliverable.

## 8. Unknown arrows and smallest useful next experiment

| Arrow / quantity | Current status | Required evidence before promotion |
|---|---|---|
| Patient sequence/isoform/genotype → displayed structure | Unverified; reference transfer only | Exact patient molecular evidence and isoform/context, not a null mutation label |
| Structure → molecular function | Unknown; no functional estimate | Qualified exact-context assay records, endpoint-specific controls, held-out evaluation and domain receipt |
| Protein abundance / cellular context | Authored ranges, not inferred from RNA or folds | Context-matched protein/cell measurements with an explicit measurement model |
| **Activity + abundance + context → cell rate** | **Dominant unmeasured bridge; authored alternatives only** | Matched molecular and longitudinal cellular readouts with units, replicates, time points and uncertainty |
| Cell rates → tissue state | Numerically tested scenario only | Independent spatial tissue/cell-state measurements at comparable physical support and model-discrepancy evaluation |
| Synthetic spots → measured tissue geometry | Deterministic synthetic support | Actual assay/section geometry and validated registration uncertainty |
| Tissue → MRI contrast | Not modeled | Qualified tissue-to-signal/acquisition model with lesion/time-matched external evaluation |

**Smallest next experiment:** qualify one exact ERBB2 molecular context and one declared functional endpoint, paired with a longitudinal cellular-behavior readout in that same context. Freeze variants/isoform, partner and ligand context, assay units, controls and replicate grouping before fitting. Predefine held-out variants and held-out assay batches/cell contexts. Compare sequence/context-only, structure-augmented, shuffled-structure, confidence-only and missingness-only baselines on identical measured examples. Fit the activity-to-cell-rate link only if the time-course supports it; otherwise retain it as an explicit assumption. Do not train on this synthetic ST artifact or treat cell-culture effects as human tissue validation.

M3 subsequently requires independent tissue endpoints at comparable physical support, lesion/time/geometry linkage and an acquisition-specific observation model before patient-MRI prediction can be considered. Thousands more folds or Monte Carlo draws would not resolve the dominant unmeasured activity-to-cell-rate relationship.
