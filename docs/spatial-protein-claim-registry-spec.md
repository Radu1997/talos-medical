# Spatial/protein capability and claim registry specification

Status: schema `talos.spatial-protein.claim-registry.v1`; preparation-only adapter implemented in `evaluation/spatial_protein_claims.py`, not a new scheduler or promotion service. It uses the existing spatial shared contract and `evaluation/spatial_mri_protocol.py` split primitives.

## Required record

Each claim is a separately hash-bound record with:

```text
schema_version, claim_id, claim_version, endpoint, units
population, material_context, inference_mode, allowed_inference_inputs
physical_support, native_resolution, requested_resolution, effective_resolution
evidence_origins, required_receipts, receipt_hashes, dependency_hashes
status, status_reasons, software_status, numerical_status, biological_validation
rights_scope, unsupported_claims, created_at, implementation_commit
measurement_status, prediction_status, validation_status, clinical_release=false
```

`status` is one of `blocked`, `failed`, `inconclusive`, or `passed` for the named claim only. `not_run` is retained for a check that has not been attempted; missing evidence is `blocked`, tested unmet criteria are `failed`, and inadequate precision is `inconclusive`. Software/numerical completion is separate and never implies biological validation.

A caller-supplied `passed=true`, completion flag, clean Git tree, or metadata assertion is not a receipt. A pass requires verified content, identity, rights, dependencies, independent agreement where required, and exact output-directory/config identity. Changed source, rights, protocol, schema, implementation, or dependency hashes create a new assessment; stale outputs cannot resume as current.

## Initial claims

| `claim_id` | Endpoint and scope | Current status |
|---|---|---|
| `q2_relative_phosphorylation_measurement` | Assay-relative pY1248/total-HER2 and declared contrast for specified material/context; not site occupancy | **blocked:** no admissible primary acquisition |
| `q3_net_growth_rate` | Viable-cell net growth, `day^-1`, with linked counts | **blocked:** no Q3 counts/linkage |
| `q3_separate_birth_death_rates` | Separate proliferation/death rates, `day^-1` | **blocked:** viable counts alone cannot identify both; independent death evidence absent |
| `spatial_registered_gene_expression` | Declared count/normalized-expression endpoint on physical section or registered support | **blocked:** component candidate only; exact release/rights/content review incomplete; MRI registration absent |
| `spatial_registered_rna_alt_fraction` | Eligible alternate molecules / eligible total molecules for a declared variant/support | **blocked:** no qualified matched allele-capable release/geometry |
| `spatial_inferred_clone_fraction` | Mixture-model clone proportion, not direct RNA alternate fraction | **blocked:** no selected, audited component release or validated local inference |
| `conditional_spatial_prediction` | Predicted declared endpoint in held-out measured regions | **blocked:** no eligible measured development/evaluation cohort |
| `mri_genotype_spatial_prediction` | MRI plus established genotype/context, no target ST at inference | **blocked:** no matched cohort, external validation or verified patient genotype |
| `teacher_incremental_value` | Frozen improvement over an identical-input baseline on measured held-out examples | **blocked:** endpoint, eligible outputs/rights and independent cohort unresolved |

A simulation may have `software_status=passed` for a named invariant while its real measurement/prediction claim remains blocked. Q2/Q3/component-only passes cannot promote patient MRI or clinical claims. `clinical_release` remains false for every record.

## Evidence dependencies and ownership

- A owns acquisition, assay provenance, operation-specific rights, and Q2 receipts.
- B owns specimen identity, assay/allele capability, geometry and registration support.
- C owns Q3/tissue/MRI protocol evidence and identifiable parameter definitions.
- D independently checks content, uncertainty, splits, state transitions and acceptance evidence.

Derived results inherit all source restrictions and hashes. A receipt from one owner cannot satisfy another owner's independent gate merely by sharing a patient, sample or filename. Unknown identity/geometry/rights is never silently converted to true.

## Serialization and UI/export

Preserve measured, derived-from-measurement, reference-transfer, teacher-predicted and synthetic origins per component. Zero, unavailable, rejected QC, and outside-support states must survive JSON/NPZ/CSV/UI round trips. Use null plus reason for unknown estimates; no synthetic fallback or zero substitution. Select by immutable configuration and receipt identity, not latest modification time.

## Current preparation adapter

`build_preparation_registry_from_files` verifies caller-pinned source bytes, output paths, Q2 configuration identity and spatial artifact identity before emitting the nine preparation claims. `verify_preparation_registry` checks claim and registry hashes, adapter/dependency identities, assessment identity, complete component origin maps and unavailable support masks. `validate_patient_evaluation_design` reuses patient/donor split checks and rejects target conditioning where prohibited; a valid design is not a biological result.

The current adapter always emits `status=blocked` and `clinical_release=false`. It has no qualification or scientific-promotion operation and duplicates no scientific calculator. Source origins remain serialized with the registry: measured MRI and expert tumour annotation do not convert synthetic spatial transcriptomics into an observed assay. Focused fail-closed tests cover forged/stale passes, re-sealed origin loss, configuration drift, support masks and cross-patient/target leakage.
