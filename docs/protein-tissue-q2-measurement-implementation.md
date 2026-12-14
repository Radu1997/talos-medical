# Q2 measurement software preparation: completion report

Implemented 14 December 2026 under the [Q2 implementation handoff](protein-tissue-q2-measurement-implementation-handoff.md).

**Outcome: software prepared; real Q2 qualification remains blocked.** No real observations were manufactured, no real-data readiness flag was promoted, and no activity/cell-rate fit, M1 promotion, patient claim, or clinical release occurred.

## 1. Implemented components

| File | Implementation |
|---|---|
| `data/protein_assays/phosphorylation_contract.py` | Versioned Q2/Q3 profiles, scoped rights, release/source/context validation, UTF-8 CSV/JSON import, explicit reciprocal analyte joins, lineage and content checks |
| `evaluation/phosphorylation_measurement.py` | Background recomputation, calibration, loading cancellation, ratio/log contrasts, censoring, predefined shared controls, technical/biological summaries, correlated uncertainty and cluster bootstrap |
| `workflows/qualify_erbb2_phosphorylation.py` | Offline CLI, current-package blocked path, sealed artifacts, deterministic resume, exact-byte manifests, stale dependency rejection and reimport verification |
| `docs/protein-tissue-q2-profile-migration.md` | Purpose-profile rationale, narrow import schema, measurement semantics, uncertainty, states and commands |
| `tests/protein_assay_fixtures.py` | Conspicuously synthetic numerical fixtures; no real assay evidence |
| `tests/test_phosphorylation_contract.py` | Profile migration, rights, units/context, analyte and origin tests |
| `tests/test_phosphorylation_measurement.py` | Pairing, arithmetic, calibration, censoring, replicate and independent covariance checks |
| `tests/test_qualify_erbb2_phosphorylation.py` | Current blocked path, deterministic replay, stale invalidation, CSV import and promotion refusal |

The outer `.gitignore` explicitly allowlists only the four new test/helper files. No raw images, observation payloads, or restricted content were added to either repository. The implementation and focused tests are versioned in two repositories; generated evidence and ignored artifacts are not included.

## 2. Profile migration and preserved v1 behavior

`q2_molecular_measurement_v2` supports a fixed 48-hour molecular endpoint without viable counts, count-well sister groups, apoptosis trajectories, or a WT structure. `q3_molecular_cellular_linkage_v2` adds longitudinal molecular/count linkage and a qualified count process. Separate death evidence is required only for separate proliferation/death claims.

Storage/processing rights permit only measurement processing. Unknown derivative-training rights keep activity-fit eligibility false. Traceable measurement of declared material is separate from exact full-sequence/structure attribution.

The existing combined v1 preflight and acquisition validator were not edited. Their historical blocked result and six codes remain intact:

```text
completed_acquisition_receipt_missing
intended_use_rights_unresolved
exact_clone_identity_unresolved
preferred_context_not_exact
raw_molecular_replicates_unavailable
sister_well_linkage_unresolved
```

The new preparation report lists purpose-specific Q2 molecular-acquisition blockers separately; it does not reinterpret Q3 sister-well linkage or derivative-training permission as universal Q2 requirements.

## 3. Measurement behavior covered

Acceptance coverage Q2-01 through Q2-22 includes:

- Current package remains blocked with no fabricated observations or changed protected inputs.
- Invalid analytes and unknown profile/schema combinations reject even when metadata is a candidate.
- A 48-hour molecular fixture passes scoped Q2 software/QC while v1/Q3 requirements remain.
- Processing permission and training permission remain independent.
- Scrambled rows replay exactly; cross-lysate/context pairs reject.
- EGF/time/treatment/double-KI mismatches reject without silent unit conversion.
- Per-pixel and integrated backgrounds recompute; double subtraction and double loading normalization are detected.
- Zero/negative/below-LOQ denominators and saturated numerators remain unquantifiable/censored without epsilon.
- Common-response calibration is required; shared loading cancels once.
- Distinct WT controls and predefined shared references are retained.
- Duplicate raw evidence rejects; technical views never inflate biological sample size.
- The first-order P/H covariance identity and shared-reference joint covariance agree with an independent deterministic Monte Carlo calculation within the frozen test tolerance.
- One culture or insufficient batches produces `biological_precision_not_established`, not bootstrap-created confidence.
- Negative/null effects and ratios above one can pass measurement QC without occupancy or mutant-only interpretation.
- Missing antibody lots and incomplete structure/sequence attribution remain explicit limitations.
- Synthetic, figure-derived, and summary mean/SEM origins cannot qualify as primary observations.
- Source, observation, pairing, normalization, rights, profile, and implementation changes invalidate stale outputs; identical replay resumes deterministically.
- Q2 receipts cannot unlock the existing assay-calibrated functional mode, cell-rate fitting, M1 promotion, patient transfer, or clinical release.

The numerical fixtures establish computational behavior only. They do not establish assay calibration, biological repeatability, molecular effects, or real-data readiness.

## 4. Current real-package output

Final verified preparation directory:

```text
experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/6d27e03916894fae1a3141b3/
```

Configuration SHA-256:

```text
6d27e03916894fae1a3141b36fc80a9e09da0efca42907d4857e1f76028fd7a1
```

Only these files are present in that directory:

```text
q2-preparation-report.json
q2-preparation-report.md
```

Observed state:

- `status=software_prepared`; real-data readiness `blocked`; `scientific_qualification=unqualified`.
- Six purpose-specific acquisition blockers; six distinct legacy v1 blockers preserved separately.
- 48 Q0/Q1 package files rehashed unchanged.
- 78 historical Q0/Q1/M0/M1/spatial dependency files rehashed unchanged, excluding the historical validation receipt from the historical set and generated Python caches.
- No `phosphorylation-observations.csv`, `measurement-pairs.csv`, populated uncertainty summary, or real measurement receipt was created for the current package.
- `q2_started=false`, `eligible_for_activity_fit=false`, `eligible_for_cell_rate_fit=false`.
- `patient_genotype_verified=false`, `ISPY1_transfer=prohibited`, `clinical_release=false`.

No historical validator was run in a mode that rewrites its receipt. The 93/93 saved Q0/Q1 integrity result is historical and was not recycled as a new Q2 result.

## 5. Newly observed test results

From `C:/Users/radur/Desktop/onkorag` using `./.venv/Scripts/python.exe`:

```bash
./.venv/Scripts/python.exe -m pytest tests/test_phosphorylation_contract.py tests/test_phosphorylation_measurement.py tests/test_qualify_erbb2_phosphorylation.py -q -p no:cacheprovider
# 40 passed in 12.95s

./.venv/Scripts/python.exe -m unittest discover -s experiments/protein-tissue-assays/zabransky-2015-erbb2-q0q1 -p "test_*.py" -v
# Ran 14 tests in 0.474s — OK

./.venv/Scripts/python.exe -m pytest tests/test_protein_function_evidence.py tests/test_protein_tissue_bridge.py tests/test_protein_tissue_uncertainty.py tests/test_protein_tissue_view.py -q -p no:cacheprovider
# 23 passed in 19.81s
```

Final artifact verification:

```bash
./.venv/Scripts/python.exe -m onkorag.workflows.qualify_erbb2_phosphorylation \
  --workspace . --verify \
  --output experiments/protein-tissue-assays/zabransky-2015-erbb2-q2/6d27e03916894fae1a3141b3
# verified_software_prepared_real_data_blocked
```

These are newly observed software results, not scientific qualification or the historical M0/M1 test total.

## 6. Remaining real acquisition requirements

A future real Q2 run needs an immutable acquisition release containing:

1. Completed provenance and explicit storage/processing permission for every source; any later training requires separate permission.
2. Declared target/control material and context with identity evidence. Unknown/contradictory identity blocks target comparison; incomplete full-sequence attribution remains a limitation.
3. Native images, raw densitometry, reproducible ROI/settings/reviewer records, and immutable source hashes.
4. Independent biological cultures/batches with nested technical observations and actual molecular time; technical views are not biological replicates.
5. Reciprocal same-lysate or validated aliquot/reprobing pY1248/total-HER2 pairing, predefined matched controls, and loading-control lineage.
6. Calibration/common-response evidence, linearity, saturation/censoring, LOD/LOQ, background definitions, and quantitative QC.
7. Frozen normalization, control, uncertainty, and repeatability rules sufficient for the intended claim.

No author contact, wet-lab commissioning, restricted access, figure digitization, fitting, training, folding, GPU work, deployment, M1 promotion, patient claim, or clinical release was performed.
