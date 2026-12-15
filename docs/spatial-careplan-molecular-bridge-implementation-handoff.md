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
| `docs/spatial-molecular-measured-evaluation-protocol.md` | Protocol-only P2 endpoint, split, controls, ablation, domain-shift, and calibration design | `1715b740f1e4b5ca32ed1bde815a36570522cdae408ecaed1eae5b0cfab828e3` |
| `docs/spatial-careplan-molecular-bridge-implementation-handoff.md` | This implementation and completion record | Updated completion record |

Outer artifact repository:

- `tests/test_patient_spatial_molecular_evidence.py`: PC-01–PC-20 plus matched-patient and CLI end-to-end checks, SHA-256 `cfe7b7ad67c0b8aa9bf4803aef2787dd18ac4a5e486ecafde62c55bd991df8be`.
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

All PC-01 through PC-20 scenarios are implemented in the new outer test module. This includes actual mocked `plan_patient` runs with the real sanitized SPA119 ledger, valid and byte-tampered attachments, a second mock patient with a matched synthetic specimen and CellGemma engineering receipt, and complete baseline-result comparisons. The matched-specimen report is explicitly an engineering fixture with no observed patient response. A separate CLI test verifies hash-argument plumbing and `workflows.json` sidecar persistence.

The final audit also exercises ligand/context changes, binding-probability endpoint substitution, wrong REF/ALT identity, decoder/baseline identity changes, shared assay controls across splits, and explicit out-of-support null serialization. The 22 focused tests pass, including all 20 required PC scenarios and the two additional end-to-end checks.

Final command, run from the outer repository:

```bash
".venv/Scripts/python.exe" -m pytest -q -p no:cacheprovider "tests/test_patient_spatial_molecular_evidence.py" "tests/test_hest_spa119_receipt_gate.py" "tests/test_spatial_protein_claim_registry.py" "tests/test_spatial_mri_readiness.py" "tests/test_spatial_proteome.py" "tests/test_spatial_alphagenome_contract.py" "tests/test_patient_pipeline.py" tests/test_*cellgemma*.py
```

Observed result:

```text
83 passed in 7.76s
```

The 22 focused tests plus the existing SPA119, spatial registry/readiness, proteome, AlphaGenome, patient-pipeline, and CellGemma regressions passed. These are software and receipt-integrity results, not biological validation or clinical utility evidence.

## Handoff completion audit

| Handoff work package | Completion evidence |
|---|---|
| P0 identity/contracts | Versioned schema, externally anchored byte/canonical hashes, lineage DAG, scoped permissions, exact case/time joins, and SPA119 reference projection are implemented and tested. |
| P0 bridge owners | Existing Boltz/AlphaGenome validators are wrapped and a content-backed CellGemma validator independently checks receipt identity, termination, perturbation, gene support, and decoder arithmetic. No network/GPU/model fitting path was added. |
| P1 workflow owner | Deterministic sidecar composition, FHIR specimen resolution, post-finalization attachment, invalid-manifest isolation, CLI plumbing, and full-result invariance are implemented and tested. |
| P1 validation owner | PC-01–PC-20, reference and matched mock workflows, CLI persistence, invalid fixtures, permission/cache regressions, and existing receipt suites pass. |
| P2 research owner | `spatial-molecular-measured-evaluation-protocol.md` freezes the conditional endpoint, donor/batch/external splits, negative controls, teacher ablations, domain-shift analysis, calibration, and stopping rules. Execution remains blocked. |
| Suggested first milestone | SPA119 reference-only and matched synthetic engineering workflows both return unchanged CarePlans with informative, separately typed research reports. |
| Completion delivery | Both repository file sets, hashes, contract versions, tests, privacy/egress boundaries, invariance evidence, blockers, and the design's official source references are recorded. Unrelated documents remain untouched. |

## Repository boundaries and next decision

The nested package repository contains unrelated pre-existing modifications/untracked documents, including the Q2 handoff and class-reference/data-flow material. They are not implementation inputs and must not be staged or overwritten. The outer repository remains limited to focused tests and sanitized receipts; dense assay data must remain excluded.

The handoff's offline engineering goals and PC-01–PC-20 acceptance decision are complete. The next scientific decision remains unchanged: without new admissible publisher units/normalization, independent registration, donor-level evaluation design, and operation-specific evidence, make **no scientific state change**. Passing the engineering gates does not open any scientific gate or authorize the protocol's execution.
