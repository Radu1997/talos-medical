# Spatial transcriptomics and protein-to-tissue progress, 13–14 December 2026

Prepared from repository history, implementation records, the Q0/Q1 report and the active Q2 preparation report. This update adds research and work orders only. Historical test results below were read, not rerun.

## In plain language

Spatial transcriptomics measures which genes are being read in particular places in a tissue sample. Our long-term goal is to connect those measurements to an MRI and eventually predict where a known mutation is expressed, with an honest estimate of uncertainty.

**Yesterday, 13 December:** the software gained a physical simulation of tissue processes and a reproducible example placing artificial RNA measurements onto a real breast MRI. It handles real distances, scan orientation, tissue support and simulated measurement noise. The I-SPY1 example contains 1,196 simulated sampling spots and 37 genes. The MRI is real; the RNA measurements are invented by the simulator. This demonstrates that the pieces connect and the coordinates work, not that we have recovered the patient's biology. See the [synthetic spatial implementation record](spatial-mri-synthetic-st-handoff.md).

**Today, 14 December:** the protein-to-tissue explorer was committed. It displays audited, previously predicted HER2 structures and explores how different assumed protein effects could change simulated tissue. It shows a range of possible outcomes rather than a single certain-looking picture. Those ranges reflect selected assumptions; they are not yet measured probabilities for a patient. Its implementation note is dated 13 December, while its commit is dated 14 December, so the work spans the two days. See the [explorer record](protein-tissue-uncertainty-implementation.md).

The HER2 evidence audit also corrected the reference used to interpret cached structures: the supposed reference candidate contains N427K relative to the curated reference, while the V777L candidate matches the curated reference plus V777L. That prevents an incorrect comparison. Reference matching still does not establish the full sequence of the actual laboratory clone. See the [Q0/Q1 report](../../../experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/qualification-report.md).

Today also brought the Q2 measurement pipeline. Think of it as a laboratory calculator with quality checks: it checks whether two protein measurements came from matching material, handles background and unreliable signals, calculates relative phosphorylation, and preserves uncertainty from shared controls and repeated experiments. It distinguishes repeat photographs of one sample from genuinely independent cultures. It is implemented and tested, but the needed raw laboratory measurements have not arrived. See the [Q2 completion record](protein-tissue-q2-measurement-implementation.md) and [reasoning handoff](protein-tissue-q2-reasoning-handoff.md).

**What we can currently claim:** a reproducible simulation, physical-coordinate handling, an uncertainty explorer, and prepared assay-analysis software. We cannot yet claim measured mutation expression across a patient's scan, a learned protein-to-tissue relationship, or biological/clinical validation. The reviewed example has zero observed spatial transcriptomes, no qualified Q2 acquisition and no verified patient genotype. A predicted protein shape is one piece of the puzzle: tissue also depends on protein amounts, interacting cells, blood supply, extracellular material and the scan acquisition.

## Evidence and dates

| Date, Europe/Berlin | Nested package commit | Recorded deliverable |
|---|---|---|
| 13 Dec, 16:45 | `e63d6dc` | Mechanistic synthetic spatial transcriptomics and aligned tissue/MRI rendering |
| 13 Dec, 21:06 | `6dc46be` | MRI-aligned synthetic ST, provenance/geometry/physics/inference contracts |
| 14 Dec, 15:43 | `c7a1fe7` | Protein–tissue uncertainty explorer and assay-qualification plan |
| 14 Dec, 21:01 | `8b1c7c5` | Versioned Q2 measurement software |

Outer repository commits on 14 December: `758b85c` versions assay metadata, `5a68366` adds readiness checks, and `b6b25b8` adds Q2 acceptance tests. The spatial delivery reports 204 passing software tests; the explorer reports 227 including overlapping regression suites. Q2 reports 40 focused tests, 14 legacy assay tests and 23 bridge tests. These totals must not be added into a count of unique tests or represented as biological evidence.

## Next milestones

1. Qualify one real, precisely defined HER2 measurement with raw evidence and reproducible uncertainty.
2. Independently establish one real spatial molecular dataset and its physical relationship to a scan. If no matched scan exists, deliver a tissue-section benchmark and explicitly leave MRI transfer unavailable.
3. Measure how molecular changes relate to cell numbers over time. One phosphorylation snapshot cannot supply a growth curve.
4. Validate tissue and acquisition-specific MRI models on independent measurements, then test whether Boltz or AlphaGenome adds useful information beyond simpler baselines.

The detailed [harness work orders](../../../exports/deepseek/harness/spatial-mri-2026-12-14/README.md) define owners, subgoals, dependencies, boundaries, proposed artifacts and 24 acceptance cases. The [research review](../../../exports/deepseek/harness/spatial-mri-2026-12-14/RESEARCH.md) explains the literature behind these choices. These are future implementation contracts, not completed experiments.

The harness lives under `exports/deepseek/harness`, which is ignored by the outer repository. This summary is in the nested package repository. No ignored evidence or handoff files were force-added, and no existing receipts were rewritten.
