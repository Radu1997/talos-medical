# Spatial evidence in the patient-to-CarePlan workflow: implementation handoff

Implementation handoff, 15 December 2026. Read the [design handoff](spatial-careplan-molecular-bridge-handoff.md), [SPA119 accession handoff](hest-spa119-accession-reasoning-handoff.md), and [claim registry specification](spatial-protein-claim-registry-spec.md) before changing scientific state.

## Result and scientific boundary

Implemented the offline **shadow-mode** spatial/molecular research sidecar and PC-01 through PC-20 acceptance coverage. The baseline CarePlan, therapy eligibility and ranking, classifier inputs, agent inputs, uncertainty calculations, and field audit are not modified by the optional report. An absent manifest preserves the previous result shape. An invalid optional manifest produces a bounded integration-error sidecar without changing the baseline result.

This is engineering integration only. No new data acquisition, payload retention, provider call, GPU work, model inference, training, registry reassessment, scientific promotion, clinical release, deployment, push, or Jira update occurred. All nine existing scientific claims remain blocked. SPA119 remains reference-only and is not linked to a patient, lesion, specimen, or MRI.

## Interfaces and changed files

Nested package repository:

| File | Role | SHA-256 before commit |
|---|---|---|
| `app/entrypoint.py` | Adds `molecular_evidence_manifest`, `molecular_evidence_sha256`, and `molecular_mode="shadow"`; attaches only after CarePlan finalization; includes evidence identity in harness checkpoints | `0dc10a045df67bccf55e0bbe1fef30b7bf371f6d0b1914ce68c5023187754e28` |
| `data/spatial_mri/patient_evidence.py` | Versioned evidence contract, exact-byte and canonical hashes, case/time joins, permission DAG, safe local reads, SPA119 reference projection | `f25de87ac93b8a0beda361bcfb128146a7982229915af9831c44a9e974501583` |
| `integrations/patient_molecular_evidence.py` | Offline Boltz, AlphaGenome, and CellGemma content validators | `43d8f9db325691eff0a93160fcfaa1173a5d0e32ba57f23c3c66926a0e1c6f0b` |
| `workflows/patient_spatial_evidence.py` | FHIR/case resolver, deterministic report composition, baseline-isolation enforcement | `2637454554e0f8f9bd38f5b93314cd6dc0b1e2be7ab2c1cbb3d8ccd7ae67eb1b` |
| `docs/spatial-careplan-molecular-bridge-handoff.md` | Unmodified design source supplied for this implementation | `290d8d0146b04e93085b159db029f10c224e096b6070f9968ad75e5cfd90fb7c` |
| `docs/spatial-careplan-molecular-bridge-implementation-handoff.md` | This implementation record | New file |

Outer artifact repository:

- `tests/test_patient_spatial_molecular_evidence.py`: PC-01–PC-20, SHA-256 `e4b7642aff665ec7b69c8e801227a523a90d8b44d9cdf804c051a90ecda3e08c`.
- `.gitignore`: allowlists only that additional focused test; no assay payloads or broad artifact inclusion.

Contract versions:

```text
talos.patient-spatial-molecular-evidence.v1
talos.patient-spatial-molecular-shadow-report.v1
```

The CLI `--molecular-evidence-sha256` anchors the exact manifest bytes. The internal `manifest_sha256` separately authenticates canonical content. This distinction prevents JSON formatting from changing scientific identity while still detecting a replaced or resealed file. Direct in-process composition requires the expected canonical root. A caller-supplied hash is an external trust anchor; recomputing an anchor from an untrusted replacement is not verification.

## Evidence and isolation behavior

The shared contract separates identity, temporal availability, endpoint semantics, lineage, operation-specific permissions, and scientific/display state. Matched cases require an exact study/patient/specimen join and timezone-aware collection, result-available, and decision-cutoff times. Reference labels such as `Patient H` are never used as a cross-study patient join. Parent permissions are inherited transitively, and cycles or missing parents fail closed.

Local JSON reads are size-bounded at the entrypoint, restricted to an allowlisted root, hash-checked, protected against traversal/symlink escape, and reject duplicate keys, non-finite JSON values, credentials, and instruction channels. No network fetch or model execution path exists in these modules.

The report is appended only as `workflows.spatial_molecular_research`. `assert_shadow_isolation` compares the complete result before and after attachment, excluding only that sidecar. Phase one makes no additional LLM call and does not expose the report to the agent or classifier. Mutating the report cannot mutate the CarePlan or measured therapy-eligibility record.

### Molecular bridges

- **Boltz:** verifies exact sequence, transcript/phasing request, chain and molecular context, cache identity, residue coverage, coordinate QC, and affinity endpoint/units. It never launches a fold. Structural confidence, affinity, abundance, activity, tissue response, and treatment effects remain distinct.
- **AlphaGenome:** verifies variant/reference identity and full REF/ALT genomic-bin and gene support in addition to track shape. Unsigned scores remain unsigned. Target-derived conditioning and prohibited MRI-plus-target-assay modes are rejected. No provider request occurs.
- **CellGemma:** verifies ordered gene-axis identity, normalization, model/tokenizer/decoder/baseline/prompt hashes, generation settings and termination, exact chemical perturbation, and independent control/baseline/residual/final-expression arithmetic. Missing genes, zero padding, spot-to-cell substitution, wrong dose/context, truncated output, and permuted axes fail closed.

Missing molecular evidence and unsupported estimates remain explicit `unavailable` records with `estimate: null`; no zero filling or fabricated uncertainty is used. Engineering fixtures prove software behavior only and never qualify real biological evidence.

## SPA119 deterministic reference result

Input ledger:

```text
experiments/spatial-component-accessions/hest-spa119/accession-ledger.json
SHA-256 af4d255f8ea39d80cafbbe86479fa0bf430351573fe5bf474e69787ad4bb4b69
```

For the reference-only mock case used in the deterministic composition check:

```text
Canonical shadow manifest SHA-256
6cef0c4e0defd6140fe7d728dcb81a0db92483c0e2b74dc0f8c986e5cdd8dcdb

Canonical shadow report SHA-256
a6d0329e457d9dce961a829e09d419d0381e215c78d442f687f6f538db5b4c7c
```

The report contains the bounded accession summary, unavailable deleted payloads, unresolved units/normalization, absent independent registration and matched MRI, and nine blocked claims. It performs no expression reanalysis and no new registry assessment.

## Acceptance and regression evidence

All PC-01 through PC-20 scenarios are implemented in the new outer test module. This includes an actual mocked `plan_patient` run with the real sanitized SPA119 ledger, a valid shadow attachment, a byte-tampered attachment, and complete baseline-result comparisons.

Final command, run from the outer repository:

```bash
".venv/Scripts/python.exe" -m pytest -q -p no:cacheprovider "tests/test_patient_spatial_molecular_evidence.py" "tests/test_hest_spa119_receipt_gate.py" "tests/test_spatial_protein_claim_registry.py" "tests/test_spatial_mri_readiness.py" "tests/test_spatial_proteome.py" "tests/test_spatial_alphagenome_contract.py" "tests/test_cellgemma_feature_comparison.py" "tests/test_candidate_cellgemma_receipts.py"
```

Observed result:

```text
75 passed in 4.84s
```

The 20 new tests plus the existing SPA119, spatial registry/readiness, proteome, AlphaGenome, and CellGemma regressions passed. These are software and receipt-integrity results, not biological validation or clinical utility evidence.

## Repository boundaries and next decision

The nested package repository contains unrelated pre-existing modifications/untracked documents, including the Q2 handoff and class-reference/data-flow material. They are not implementation inputs and must not be staged or overwritten. The outer repository remains limited to focused tests and sanitized receipts; dense assay data must remain excluded.

The next engineering decision is whether this exact shadow contract is suitable for review and integration with other patient fixtures. The next scientific decision remains unchanged: without new admissible publisher units/normalization, independent registration, donor-level evaluation design, and operation-specific evidence, make **no scientific state change**. Passing PC-01–PC-20 does not open any of those scientific gates.
