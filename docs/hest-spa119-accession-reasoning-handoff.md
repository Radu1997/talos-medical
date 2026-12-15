# HEST SPA119 accession: reasoning handoff

## Decision boundary

The SPA119 accession is a **verified component-accession and regression checkpoint**, not a scientific qualification or promotion.

The outer-repository commit is:

```text
26b0a6843adc231eb7e184db7eb456cbd4345ddd
Add HEST SPA119 accession regression gate
```

It contains the receipt-gate tests, nine sanitized receipts, and line-ending rules. Its working tree was clean after the commit. This handoff belongs to the separate nested package repository; it is not part of that outer commit.

No training, scientific promotion, clinical release, registry reassessment, EGA access, or authorization for another dataset occurred. All nine scientific claims from the preceding spatial-protein work remain blocked. No push or Jira update was performed.

If no new admissible evidence is supplied, the correct reasoning decision is **no scientific state change**.

## Read these first

Outer repository, `C:\Users\radur\Desktop\onkorag`:

1. `tests/test_hest_spa119_receipt_gate.py` — executable tamper/resealing and lifecycle regression contract.
2. `experiments/spatial-component-accessions/hest-spa119/receipt-manifest.json` — receipt inventory and content hashes.
3. `experiments/spatial-component-accessions/hest-spa119/verification-report.json` — bounded observed findings and independent verification result.
4. `experiments/spatial-component-accessions/hest-spa119/accession-ledger.json` — sample identity, payload identities, and observed measurements.
5. `experiments/spatial-component-accessions/hest-spa119/gpu-lifecycle.json` and `worker-deletion-receipts.json` — worker and cleanup evidence.
6. `experiments/spatial-component-accessions/hest-spa119/alignment-qc.png` — publisher-coordinate overlay QC only.
7. `.gitattributes` — canonical LF rules for the receipts and test; QC PNG is binary.

Nested package repository:

8. `docs/spatial-protein-claim-registry-reasoning-handoff.md` — preceding scientific-claim state and reasoning boundaries.

The receipts are sanitized evidence, not redistributable assay data. Do not treat the QC image as independent histology registration.

## Source and immutable payload identities

- Dataset: `MahmoodLab/hest`
- Revision: `7e8d5a0b0aace41d8c8ec0f6ecea80e4ad2a61ec`
- Sample: SPA119, Patient H, section H3
- Combined payload size: `217543421` bytes

| Payload | SHA-256 |
| --- | --- |
| `st/SPA119.h5ad` | `bf998349590a3459ca7ac62f59c6b60d474f62ea21f331071619593abca3f113` |
| `metadata/SPA119.json` | `a33baa4ebac09fe11bf947948fa94593fdd979c064f26a10e55daab7530142b5` |
| `wsis/SPA119.tif` | `bd9e9efd14569091436dae7f5640077229915c52c835467f776c7fcddac39ea9` |

Metadata CSV SHA-256:

```text
5703d7169c7a31aa4cc74a900df9179326e0cc51bda617a1cf7ac179b6ed5d63
```

All nine identity fields match. All 27 common CSV/JSON metadata fields are semantically equivalent after representation normalization. The source metadata JSON contains non-standard `NaN`; sanitized receipts represent non-finite values as `null`.

## Observed expression and coordinate state

- Matrix: 510 observations × 14,873 features; dense `int64`; values 0–310.
- No expression layers or raw matrix were present.
- Observation and feature totals agree with matrix sums.
- Exact processing units and normalization are **not declared** in the inspected metadata or `uns`.
- Every mitochondrial flag is false and every mitochondrial count is zero. This is not informative mitochondrial QC and must not be reported as evidence of mitochondrial absence or quality.
- There are 510 unique barcodes, with no missing/nonfinite coordinates and no duplicate coordinates.
- Every `obsm["spatial"]` row exactly matches the explicit full-resolution observation columns.
- Median nearest-neighbor spacing: `281.4670598983648 px`.
- CSV-derived spacing expectation: `291.01937603807716 px`.
- Ratio: `0.9671763568812597`.

These observations establish the inspected payload's internal structure, not biological accuracy or fitness for model training.

## Observed image and geometry state

- TIFF dimensions: 9,319 × 9,889 pixels; seven pyramid levels.
- TIFF pixel size: `0.6881798619144083 µm`.
- CSV-derived pixel-size estimate: `0.68723946399305 µm`.
- Relative difference: `0.0013683700815059208`, approximately 0.137%.
- Embedded image shape: `[1000, 942, 3]`; every scaled coordinate lies within it.
- QC canvas: 1164 × 1308 pixels; tissue image: 1164 × 1236 pixels; all 510 spots drawn.

Publisher coordinate consistency is established. **Independent histology registration is not verified.** The consistency of publisher-provided coordinates with publisher-provided images does not establish independent landmark registration, correct source spot selection, or matched MRI linkage.

## Regression and independent verification

The outer commit contains 11 focused receipt-gate tests. They cover resealing and tamper rejection for payload hashes, coordinates, scientific claims, cleanup, JSON validity, PNG dimensions, unsafe paths, and local-payload exclusion.

Final combined test result:

```text
30 passed in 3.63s
```

Reproduce from the outer repository:

```bash
".venv/Scripts/python.exe" -m pytest -q -p no:cacheprovider "tests/test_hest_spa119_receipt_gate.py" "tests/test_spatial_protein_claim_registry.py" "tests/test_spatial_mri_readiness.py"
```

The independent receipt checker also returned:

```text
status=PASS
checks_passed=46
local_assay_payloads=0
both_workers_deleted_and_verified=true
nine_scientific_claims_remain_blocked=true
```

These are regression and evidence-integrity checks, not biological validation.

## Reproducibility requirements

SPA119 JSON/log receipts and `test_hest_spa119_receipt_gate.py` are normalized to LF through `.gitattributes`; the QC PNG is binary. The manifest's three updated hashes refer to canonical LF content. Do not replace them with superseded CRLF hashes. Preserve this normalization when editing or regenerating receipts, then rerun the manifest/checker and focused tests.

Key checkpoint hashes:

```text
receipt-manifest.json
ca6526887f7845743d8f42b6aa13825c5430abe4910bd0e0be9f6ad104b10de1

verification-report.json
7499f6bb301d12838f7b5d9a752bf3c20f269b4b343c33b60de1743f190d189d

accession-ledger.json
af4d255f8ea39d80cafbbe86479fa0bf430351573fe5bf474e69787ad4bb4b69

alignment-qc.png
dde33b620286612020b41ad8f49e39bcf6a94b5cb26535576759468129f24b9e

test_hest_spa119_receipt_gate.py
f6cdaf8301ed3ef49c495a580ec20d65eb068ab4bd0c72f29e4808f9c6ca2fa3

.gitattributes
43d6700f488cf589b8c41acef15e57ca6f9353736d7db37103b40c9825305edb
```

## Lifecycle and local-data boundary

Workers:

- `0b5006e5-afbe-4341-aa7c-7bdd6fb51cb5`: initial unconfigured worker; no payload downloaded; deletion verified.
- `97e4531a-ef5e-4253-abe8-01a8420e8db9`: SPA119 verification worker; deletion verified.

The remote credential was removed. Payloads were deleted with the verification worker. No assay payloads remain locally. Do not recreate workers or download additional data unless separately authorized and needed for a defined evidence gate.

## Next reasoning gates

1. Obtain explicit publisher evidence for expression processing units and normalization before interpreting counts or making cross-sample quantitative comparisons.
2. Obtain independent registration landmarks and source spot-selection evidence before making spatial-mapping or image-registration claims.
3. Enforce Patient-H donor-level splitting before any future model development; section-level random splitting would risk donor leakage.
4. Consider upstream H3 archive membership only if separately authorized and relevant to a specific evidence gap; accession alone does not authorize it.

Do not infer training eligibility, clinical validity, allele-specific capability, matched MRI linkage, or independent histology registration from this accession. Without new admissible evidence, retain the current component-only state and leave all scientific claims blocked.
