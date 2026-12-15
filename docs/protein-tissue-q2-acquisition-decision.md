# Q2 acquisition decision: ERBB2 phosphorylation

Reviewed 14 December 2026 under assignment A in `exports/deepseek/harness/spatial-mri-2026-12-14/01-Q2-EVIDENCE.md`.

## Decision

**No admissible real acquisition release is currently available. Q2 remains `blocked`, not `passed` or scientifically `failed`.** The completed measurement software is unchanged. No observation table, measurement receipt, fit, training run, or readiness promotion is justified by the existing publication package.

This is a bounded source inventory, not a new systematic search or proof that private/unindexed data do not exist. The active preparation configuration is `6d27e03916894fae1a3141b36fc80a9e09da0efca42907d4857e1f76028fd7a1`; its sealed `artifact_sha256` is `2d71797520a2530f19bc4e0871f6b720fc84b6fa5ae22733c8098dd6e60ebbdc`. The active output is `experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/6d27e03916894fae1a3141b3/`; do not select the superseded `0ac7ec99788f8025ed6acd28` directory.

## Requirement inventory

`Available` below means available for the named Q2 requirement, not merely mentioned in an article.

| Q2 v2 requirement | Decision | Existing evidence and exact gap |
|---|---|---|
| `completed_acquisition_receipt_missing` | **unavailable** | `acquisition-receipt-template.json` is a template, not a completed, hash-bound acquisition release. Supply a new immutable release identity and manifest. |
| `measurement_processing_rights_unresolved` | **unavailable** | `rights-receipt.json` permits the recorded reading/factual metadata inventory only. It does not establish storage/processing permission for an unacquired primary release. Training permission is a separate unresolved gate. |
| `declared_material_context_release_missing` | **unavailable** | Q0/Q1 context records identify candidate endogenous MCF-10A ERBB2 V777L/control material, but no acquisition-level target/control identity, untreated low-EGF context, actual harvest, or clone-to-lane mapping is supplied. No contradictory new identity evidence was found. |
| `raw_molecular_replicates_unavailable` | **unavailable** | The article/supplement and summaries are not native images, unedited densitometry, independent-culture observations, or actual-time replicate records. Do not digitize figures into primary observations. |
| `molecular_pairing_and_quantitative_qc_unavailable` | **unavailable** | No reviewable reciprocal pY1248/total-HER2 lysate/aliquot map, matched-control assignment, loading lineage, calibration, linear response, saturation/LOQ, background, or reviewer record was supplied. |
| `biological_repeatability_evidence_unavailable` | **unavailable** | No acquired independent biological batches/cultures establish repeatability. Multiple exposures, ROI measurements, spots, or figure panels cannot substitute for independent cultures. |

No required item is marked `contradictory`; the problem is missing acquisition-level evidence. If future records conflict, preserve both records and block the affected claim rather than selecting the more convenient one.

## Source ledger

| Evidence class | Location | SHA-256 / identity | Permitted role |
|---|---|---|---|
| Active preparation report | `experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/6d27e03916894fae1a3141b3/q2-preparation-report.json` | configuration and artifact hashes above | Current software/blocker state; no primary observations |
| Frozen public search receipt | `experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/public-evidence-search.json` | `912f2fe876cb622a1056a6ba1dd8761bbaaa3f2da3e8b23ab57415e10b6158c3` | Bounded negative search result; not proof of universal absence |
| Rights receipt | `experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/rights-receipt.json` | `b76a5b393cc8971d3cc182d194c5af72c76f733e7f3316d04e3aebb05400a2f0` | Scoped metadata use; unresolved training and unacquired-primary rights |
| Source ledger | `experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/source-ledger.json` | `1f02f3878ecc88f96e5729a8208c453f9695cff9202703bad21b4d3800b836aa` | Source identity and integrity; not band identification or biological replication |
| Context ledger | `experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1/variant-context-ledger.json` | `5baab26b055833f4e97bc47ce03b35ea93bdf3a3ebd68dfd9c5b18b894884945` | Candidate material/context inventory; not complete assayed-clone proof |
| Public article | [Zabransky et al., 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4653184/) | local article SHA `e5a8bda2c46fa897d8d61242ecd7519700bce3d40a53f44c03b0c3d7550cc56a` | Methods/context; no qualifying raw package identified in the frozen search |

## Narrowed, unsent acquisition checklist

Request or independently acquire only a declared release containing:

1. Endogenous MCF-10A V777L and separately identified targeted-WT controls; parental MCF-10A remains a separate control. Untreated `0.2 ng/mL EGF` and a source-compatible 48-hour molecular harvest must be explicit, not inferred.
2. Native images, unedited numerator/denominator densitometry, ROI and background formulas, acquisition/exposure settings, reviewer identities, and immutable hashes.
3. Same-lysate or validated aliquot/reprobing pY1248/total-HER2 pairing, predefined matched controls, and loading-control lineage.
4. Independent biological batches/cultures with nested technical observations and actual harvest times. Choose replication from a prospective precision/design analysis; no universal count guarantees adequacy.
5. Antibody/reagent identity and lot status, calibration/common-response evidence, linearity, saturation/censoring, LOD/LOQ, and loading/QC evidence.
6. Frozen normalization, control, inclusion/exclusion, uncertainty, and repeatability rules before inspecting target contrasts.
7. Explicit storage/processing permission for each acquired artifact. Any future fitting requires separate derivative/training permission.

The existing `q2-evidence-request.md` remains unsent. This inventory does not authorize author contact, experiment commissioning, restricted access, or a new wet-lab study.

## Re-entry condition

Reconsider Q2 only when a new immutable release supplies changed evidence hashes and an operation-specific rights receipt. Reuse `workflows/qualify_erbb2_phosphorylation.py`; do not repeat the unchanged blocked run as though it were new scientific evidence. A future Q2 measurement pass would still leave activity/cell-rate fitting, patient transfer, and clinical release blocked.

**Resource use:** local document inspection only; no downloads, paid APIs, GPUs, folding, training, deployment, or generated scientific observations.
