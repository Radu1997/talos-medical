# Spatial dataset capability matrix and eligibility decision

Reviewed 14 December 2026 under assignment B in `exports/deepseek/harness/spatial-mri-2026-12-14/02-SPATIAL-TRUTH.md`.

## Decision

**No reviewed source establishes an eligible matched MRI–spatial-molecular release. Use component-specific datasets only; keep registered MRI measurement and MRI-based prediction blocked.** This is a public-metadata and local-file inventory, not dataset acquisition, a systematic search, or proof that no matched dataset exists.

No local HEST or Tumoroscope release was identified in the scoped `data/` and `experiments/` inventory, and no large or restricted payload was downloaded. Public source counts must be pinned to a release before use: sample/profile counts are not automatically donor counts.

## Capability matrix

| Capability | I-SPY1 / TCIA | HEST-1k | Tumoroscope breast example |
|---|---|---|---|
| Source and scope | [TCIA collection](https://www.cancerimagingarchive.net/collection/ispy1/): 222 subjects; DCE-MRI and annotations | [2024 paper](https://proceedings.neurips.cc/paper_files/paper/2024/hash/60a899cc31f763be0bde781a75e04458-Abstract-Datasets_and_Benchmarks_Track.html) and [current repository](https://github.com/mahmoodlab/hest): paired ST/H&E collection | [Article](https://pmc.ncbi.nlm.nih.gov/articles/PMC11522407/) and [processed data/code](https://github.com/szczurek-lab/Tumoroscope) |
| Donor / sample count | 222 subjects in collection; one local example, `ISPY1_1002` | Paper reports 1,229 ST profiles from 153 cohorts; current README reports 1,276 paired ST/H&E samples. Donor count and exact eligible breast subset require per-sample metadata and a pinned release | One breast donor, three sections (SB1–SB3), two nearby ST layers per section; 11,461 selected cancerous spots in the reported analysis. These are not independent donors |
| Specimen / time | Serial MRI visits; no matched physical ST section established in the reviewed source | Section/platform/time metadata vary by source; audit selected sample rather than infer from collection name | Adjacent WES/ST material and section layers; acquisition time and any treatment interval still require source-record verification |
| MRI and geometry | DCE-MRI and expert tumor segmentation; MRI/mask affines support scan-to-mask mapping, not tissue-section localization | H&E/ST alignment is the supported component; matched MRI and section-to-scan chain not established | H&E/ST and adjacent-layer relationships; matched MRI and section/block-to-scan transform not established |
| Spatial expression | No measured ST in the reviewed local example | Measured ST/H&E can support a sample-specific expression component after eligibility review | Measured ST and H&E can support section-level expression/clonality research with their stated model limitations |
| DNA variant and RNA allele evidence | No verified `ISPY1_1002` ERBB2 genotype or matched allele-capable ST | Per-sample variant/raw-read capability unknown until audited; ordinary gene counts are not RNA alternate fraction | WES plus processed alternate/total ST mutation counts support explicit clone-mixture inference, not automatic direct RNA-alt validation. Raw molecule identity, deduplication, bias and callability require artifact-level review; WES/scRNA EGA access does not prove raw ST-read permission |
| Independent protein evidence | Collection molecular tests do not supply matched pY1248/total-HER2 spatial measurements | Not established by collection-level metadata | H&E-derived cell estimates are not independent protein abundance or phosphorylation measurements |
| Access and rights | TCIA lists CC BY 3.0 and requires citation/policy compliance; this does not invent absent modalities | Current repository states CC BY-NC-SA 4.0; verify selected sample, upstream source and every intended use. Collection access is not blanket teacher-training permission | Article is CC BY 4.0, but article, code, processed data and raw sequencing have distinct rights. Bulk WES/scRNA data are under EGA `EGAS00001006851`; no controlled access was requested |
| Permitted project role now | Imaging component and synthetic software fixture | Potential section-only expression/histology benchmark after pinning a sample and rights | Potential section-only allele/clone-inference benchmark after raw lineage and rights review |
| Blocking gap for end-to-end claim | Real matched ST, specimen geometry and genotype absent | Matched MRI and physical section-to-scan chain absent | Matched MRI and physical section-to-scan chain absent; independent donors also needed for population prediction |

## Local fixture boundary

`experiments/ispy1-spatial-mri/ISPY1_1002/manifest.json` has SHA-256 `75b6d6c524ff483b9353d7fdf3700800571adf66378c807aeae91d9ca7dcb9c8`. It records measured MRI, an expert mask, 1,196 **synthetic** spots, 37 genes, zero observed transcriptomes, no raw reads, and `eligible_for_training=false`. Its MRI/mask coordinate mapping is useful software geometry, not a section-to-MRI registration or a measured tissue segmentation. The original MRI SHA-256 is `f841957a576f271ffa78043acfe42ec6a4d2d404f9d2fd8ee73719e717d8aff4`; the expert mask SHA-256 is `752f3da7f63475c192902f2feb848a569378b49de2287ee2da323f3cfd209a71`.

## First feasible component target

Start with **measured gene expression in a declared tissue section**, not MRI mutation expression. A later allele endpoint must be separately established with genome/transcript version, REF/ALT orientation, mapping/base-quality rules, deduplicated molecule identities, bias/error estimates, and callability. Zero eligible allele coverage is unavailable, never wild type or zero expression. Clone fraction remains an inferred mixture-model output and must not be relabeled direct RNA alternate fraction.

Before selecting a real component release, create an accession ledger with exact artifact/version, donor/section grouping, assay chemistry, units, source hashes, permitted operations, and known duplicate overlap with other releases. Keep sample-level inclusion criteria fixed before outcome review.

## Geometry and measurement-support specification

A future registered-measurement release must supply:

1. Spot-to-histology coordinates, physical section/block/specimen identity, section thickness/orientation, fixation and deformation records, acquisition times, and intervening treatment.
2. A transform chain to the exact MRI series/frame with direction, units, affine/deformation hashes, applicable support, inverse validity, and independent landmarks. Shared patient identifiers and image resizing do not qualify.
3. Calibration landmarks separated from withheld registration-QC landmarks. Report physical error in millimetres against a task-specific budget derived from spot support, slice profile, MRI resolution and downstream sensitivity; no universal threshold.
4. A nonnegative molecular support operator with partial coverage and effective resolution. Use `sum(w_ji * expected_alt_i) / sum(w_ji * expected_eligible_total_i)` only for a declared physical sampling model and informative denominator; a zero denominator is unavailable.
5. Correlated transform uncertainty shared across all spots. A single measured section cannot become a measured whole volume; unsupported regions remain masked.

For Tumoroscope's reported breast data, shallow ST coverage motivates probabilistic inference but does not turn inferred clone fractions into direct allele measurements. For HEST, expression-morphology pairs do not establish MRI linkage or allele capability. For I-SPY1, real image contrast does not measure RNA, protein abundance or phosphorylation.

## Current receipt and next owner

- `spatial_registered_measurement`: **blocked — `unregistered`, `insufficient_paired_patients`**.
- `section_component_benchmark`: **candidate only — exact release, rights and content audit not completed**.
- `mri_genotype_inference`: **blocked — no eligible matched measured cohort or patient-level evaluation**.
- Next spatial owner: pin one small component release and its rights/identity manifest before any download or parser change; retain a blocked/component-only receipt if geometry is missing.

**Resource use:** public metadata and local manifests only; no dataset download, access request, paid API, GPU, training, folding or deployment.
