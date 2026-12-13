# MRI-aligned synthetic spatial transcriptomics — reasoning-model handoff

## Scope and non-negotiable evidence boundary

The executable example is **synthetic spatial transcriptomics aligned to deidentified I-SPY1 MRI geometry**. The DCE-MRI voxels are measured source data and the tumor mask is an expert annotation. Every RNA count, tissue program, spot and overlay is simulated. There are **zero observed transcriptomes**, no matched spatial assay, no biological validation, no clinical validation and no clinical release.

This package is a software/numerical fixture, not a patient-specific transcriptome, a trained predictor, evidence of treatment response, or a substitute for pathology. It is explicitly marked `eligible_for_training=false`. The image and mask inputs were not modified.

The reviewed parent commit was `e63d6dc5d1ad53052f1740acfd4dd0e1caf8169f`. The example manifest was generated from the reviewed working tree before the final implementation commit, hence `working_tree_implementation=true`; its `implementation_sha256` pins the generator source bytes.

## Implemented components

- `workflows/ispy1_synthetic_st.py`: hash-checked I-SPY1 source resolution, affine-based MRI-to-mask sampling, deterministic transport/biochemical simulation, tissue-supported spots, sealed NPZ/JSONL/PNG export, resume and reimport verification.
- `data/spatial_mri/`: source/provenance contracts, inventory and patient-separated split helpers.
- `imaging/spatial_mri_physics.py`: dimensioned spin-echo/observation and conservative-transport numerical fixtures. These are not claimed calibrations of the acquired I-SPY1 MRI.
- `imaging/spatial_mri_registration.py`: physical units, array order, LPS/RAS frames, support and uncertainty contracts.
- `model/spatial_alleles.py`: allele-molecule deduplication, count posteriors and MRI projection contracts; allele readout is **not simulated** in the example.
- `model/spatial_mri_model.py`: probabilistic baselines, leakage controls and fail-closed learned-mode gates.
- `integrations/spatial_alphagenome.py`: offline signed-evidence and permissions contracts; no provider call or training permission is inferred.
- `integrations/spatial_proteome.py`: sequence-linked structure hypotheses and exact-context cache; no fold is launched and structure is not treated as causal transcription evidence.
- `evaluation/spatial_mri_protocol.py`: frozen evaluation/promotion contracts with patient-level evaluation requirements.
- `workflows/spatial_mri.py`: deterministic sealing, dependency receipts, safe export/reimport and scientific-mode gates.

The generator reuses `imaging/spatial_mechanistic.py` for finite-volume transport, biochemical programs and negative-binomial observation. In the delivered example, accepted AlphaGenome regulatory effects = **0** and accepted structural-expression hypotheses = **0**. AlphaGenome/Boltz adapters constrain evidence handling; they did not supply patient-specific effects or generate measurements.

## Source geometry and immutability

Case: `ISPY1_1002`.

| Input | Shape | Native spacing | SHA-256 |
|---|---:|---:|---|
| DCE-MRI | 256 × 256 × 60 | 0.78125 × 0.78125 × 2.0 mm | `f841957a576f271ffa78043acfe42ec6a4d2d404f9d2fd8ee73719e717d8aff4` |
| Tumor mask | 200 × 200 × 120 | 1 × 1 × 1 mm | `752f3da7f63475c192902f2feb848a569378b49de2287ee2da323f3cfd209a71` |

The mask contains 5,091 tumor voxels, with native-index bounding box `[88, 78, 65]` to `[112, 105, 97]` (stop exclusive). The 16-voxel-margin crop has origin `[72, 62, 49]` and shape `[56, 59, 64]` (211,456 voxels). All 5,091 tumor voxels remain in the crop.

MRI intensities are sampled on the native isotropic mask grid by `inv(mri_affine) @ mask_affine` and trilinear interpolation. The mask is cropped without resampling. Shape-based resizing is not used. Percentile normalization (positive-voxel 1st and 99.5th percentiles) applies only to a derived model array; the original MRI voxels are preserved and used unchanged as the overlay background.

## Tissue support and display registration

Tissue support is a **synthetic geometry prior, not a measured tissue segmentation**:

1. Normalize the derived crop intensities to `[0, 1]`.
2. Select voxels above `0.15`, union the expert tumor mask.
3. Retain 26-connected components intersecting that mask and fill internal holes.
4. Export candidate spots only inside the resulting support; all expert tumor voxels are retained.

The crop contains 78,325 supported voxels and 133,131 excluded voxels. Of 3,360 candidate spots, 2,164 were excluded and **1,196** were exported. The stored 3D spots are not thinned merely to improve the picture.

For display, the original MRI axis-2 slice 38 is shown with a 4 mm slab. A stored spot is displayed only if the displayed-slice pixel maps to tissue support and exceeds the declared crop-derived display threshold, or is in the expert tumor mask. Of 124 slab candidates, 78 were excluded and **46** displayed. One displayed MKI67 spot has zero synthetic counts and uses a distinct open marker. No marker means no displayed synthetic spot, not a measured zero.

The background is transposed from MRI `[i, j]` to `[j, i]`; scatter `x=i`, `y=j` must use the same convention. The focused regression captures the scatter call and checks this mapping. World coordinates are stored in RAS+ millimeters; LPS is the explicit `[-x, -y, z]` conversion. Coordinates, crop bounds, tissue support, library sums, source hashes and artifact hashes are checked on reimport.

## Model and assay parameters

- Output schema: `talos.ispy1-synthetic-spatial.v1`.
- Nested mechanistic model: `finite-volume-transport-transcription/v1`.
- Seed: `1118046471723610737` (first 60 bits of the source-MRI SHA-256).
- Crop margin: 16 native mask voxels; spot stride `[4, 4, 4]`, corresponding to 4 mm spacing.
- 37 genes; coarse synthetic 3D spots, not Visium/Xenium/CosMx measurements.
- Transport: 240 explicit conservative finite-volume steps; `dt_s=0.23841139147238485`; simulated duration `57.218733953372364` seconds.
- Native transport voxel size: 1,000 µm; zero-flux external boundaries.
- Oxygen diffusivity: 1,500 µm²/s; oxygen consumption: 0.025/s; arterial oxygen: 1.0.
- Observation: negative-binomial counts, base library size 1,200, dispersion 18.0, oxygen/necrosis-linked RNA integrity.
- Progression-fraction scenario: 0.5; no administered drug (`drug_exposed=false`). The generic transport drug parameters are not a therapy or dosing claim.
- Precision: float64 transport, float32 expression, uint32 counts.
- Total synthetic counts: 1,279,324; spots with zero total counts: 0.
- Public reference priors: four genes (`BRCA1`, `ERBB2`, `ESR1`, `TOP2A`) from the recorded 10x Visium reference. They are population transfer priors only, not matched I-SPY1 measurements or fitted patient effects. Raw reads and allele-resolved readouts are unavailable.

All equations, transport constants, prior lineage and accepted-effect counts are recorded in `experiments/ispy1-spatial-mri/ISPY1_1002/manifest.json`. Consult that sealed manifest rather than treating this summary as the machine-readable contract.

## Delivered example and exact hashes

Output directory: `experiments/ispy1-spatial-mri/ISPY1_1002/` in the outer workspace.

| File | Bytes | SHA-256 |
|---|---:|---|
| `manifest.json` | — | `75b6d6c524ff483b9353d7fdf3700800571adf66378c807aeae91d9ca7dcb9c8` |
| `spatial-counts.npz` | 83,555 | `38c7bf70f99f224e62a759b7aed4808db811d24fa516ef72335e60dd9caa9907` |
| `spots.jsonl` | 1,189,310 | `db9acf054d0031326868ae9107b07e7074b0c9f88726481ed67b82019e8000d7` |
| `mri-spatial-overlay.png` | 576,049 | `165d1d722b34e890a37f8c7e0722e9e42065ca5f96b648aa4dfca0345e249ed4` |

The sealed `artifact_sha256` inside the manifest is `dd167d0cf780630ddb812de7304b20105c669a19592252a77d481331c7f333b8`. This is distinct from the SHA-256 of the manifest file bytes. Generator implementation SHA-256: `39f0a8ad65e57fc51bec6e5ee81d73f0d80c4bbe25993bb115ec9bd8f0cde0e9`.

The NPZ is deterministic and contains no object arrays or timestamped ZIP entries. JSONL contains per-spot synthetic provenance, crop/full-mask/world coordinates, tissue support, MRI intensity, compartment fields, library sizes and all 37 gene counts. Rerunning the identical command reported every output as `resumed`, with unchanged hashes. Independent `--verify` reimport passed. These checks establish software reproducibility, not biological accuracy.

## Reproduce from the outer workspace

Use the project virtual environment. Generation requires the already-declared local I-SPY1 source files and `experiments/spatial-reference/priors.json`; missing or changed source hashes fail closed.

```bash
./.venv/Scripts/python.exe -m onkorag.workflows.ispy1_synthetic_st \
  --case ISPY1_1002 --margin 16 --transport-steps 240 \
  --spot-stride 4 4 4 --library-size 1200
```

Verify the sealed package and unchanged sources:

```bash
./.venv/Scripts/python.exe -m onkorag.workflows.ispy1_synthetic_st \
  --case ISPY1_1002 --output experiments/ispy1-spatial-mri/ISPY1_1002 --verify
```

An existing different artifact is not overwritten; use a new `--output` directory for a different configuration. A resumed identical artifact is accepted byte-for-byte.

Installed/observed dependencies: `nibabel==5.5.0`, `scipy==1.18.1`, `numpy==2.5.3`, `matplotlib==3.11.2`; test runner `pytest==9.1.1`. Matplotlib uses workspace `.tmp/matplotlib` for its cache.

## Observed verification results

Run from `C:\Users\radur\Desktop\onkorag` with `./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider ...`.

- Focused I-SPY1 generator tests, including the MRI scatter-axis regression: **6 passed in 6.12 s**.
- MRI data/registration/physics/inference/workflow/readiness plus I-SPY1 generator: **130 passed in 12.73 s**.
- Mechanistic/count/legacy spatial/fold-cache regressions: **61 passed in 34.19 s**.
- Active spatial server/viewer regressions: **13 passed in 2.95 s**.
- Aggregate: **204 passed**, no observed failures in these suites.

Commands for the three final suites:

```bash
./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider \
  tests/test_spatial_mri_data_contract.py tests/test_spatial_mri_acceptance.py \
  tests/test_spatial_mri_registration.py tests/test_spatial_alleles.py \
  tests/test_spatial_alphagenome_contract.py tests/test_spatial_proteome.py \
  tests/test_spatial_mri_physics.py tests/test_spatial_mri_inference.py \
  tests/test_spatial_mri_workflow.py tests/test_spatial_mri_readiness.py \
  tests/test_ispy1_synthetic_st.py

./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider \
  tests/test_spatial_mechanistic.py tests/test_spatial_counts.py \
  tests/test_spatial_transcriptomics.py tests/test_active_spatial_transcriptomics.py \
  tests/test_cbioportal_spatial_transcriptomics.py tests/test_synthetic_mri.py \
  tests/test_structure_tissue_bridge.py tests/test_fold_cache.py

./.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider \
  tests/test_active_spatial_server.py tests/test_spatial_viewer.py
```

## Repository boundary and unfinished work

The actual Git root is `src/onkorag`. The implementation modules and this handoff are inside it. The outer `tests/` directory and `experiments/ispy1-spatial-mri/` example are intentionally outside the nested Git root and are not included in the implementation commit. Historical sealed receipts under `experiments/spatial-mri/` record the earlier 198-test run and must not be rewritten to imply this later result.

No GPU, model training, protein folding, paid API call, large download, deployment or frontend modification was performed. No AlphaGenome/Boltz effect was silently introduced.

Next scientific work, not completed here:

1. Acquire properly consented/deidentified matched MRI and real spatial-transcriptomics sections with assay metadata and rights to use them.
2. Establish physical section-to-MRI registration, uncertainty and out-of-domain handling; do not infer correspondence from image shape.
3. Freeze patient-separated evaluation and compare against non-spatial and population baselines on real held-out patients.
4. Perform biological validation and independent external review before making any patient-specific or clinical claim.
5. Integrate the sealed package into the viewer through an explicit synthetic-data boundary, retaining source hashes and the not-measured label.

Do not relabel this fixture as measured RNA or use its software tests as biological validation.
