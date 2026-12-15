# Spatial evidence in the patient-to-CarePlan workflow

Research and implementation handoff, 15 December 2026. **Design only: no runtime implementation, new acquisition, inference, training, registry reassessment or scientific promotion was performed.** Read the [SPA119 handoff](hest-spa119-accession-reasoning-handoff.md) and [claim registry specification](spatial-protein-claim-registry-spec.md) first.

## 1. Decision: integrate evidence before changing decisions

Introduce an optional, separately typed spatial/molecular research report alongside the existing patient-to-CarePlan result. First release it in **shadow mode**: the baseline CarePlan, therapy eligibility, treatment ranking and existing conformal calculations must remain unchanged. The report explains available spatial evidence, molecular hypotheses, limitations and the next useful measurement.

This establishes a useful bridge now: patient/specimen identity and decision time select relevant evidence; validated adapters assemble an auditable research report; unsupported observations remain absent. It does not claim that a real treatment decision can yet be improved by the molecular models. Letting these features change the classifier, agent prompts or eligible therapies is a separate future experiment requiring measured outcomes and new calibration. Research output must not enter clinical decision-making through a narrative side door.

SPA119 is a component reference, not a patient observation for an arbitrary FHIR bundle. Its 510 × 14,873 matrix is observed expression, but exact processing units and normalization are unresolved, independent histology registration is unverified, no matched MRI is established, and the assay payloads were deleted. Sanitized receipts permit an accession-status report, not rerunning expression analysis. Integer values do not prove raw UMI counts. Keep Patient H grouped across all sections and derived patches in future development splits. The current nine scientific claims remain blocked.

## 2. Source inspection: reuse and hardening targets

| Existing source | Current role | Required integration work |
|---|---|---|
| [app/entrypoint.py](../app/entrypoint.py), `plan_patient` | Validates FHIR, excludes known reference-donor overlap, builds patient state, runs agent, evaluates eligibility, formats outputs | Add optional research-report composition after baseline finalization; do not inject new features into `agent.run` in shadow mode |
| [agent/tools.py](../agent/tools.py), `Evidence` | Source-typed text and therapy metadata | Current fields do not encode the complete specimen, geometry, model and permitted-use contract; use a typed sidecar and explicit projection rather than overloading `clinical_study` |
| [planning/pipeline.py](../planning/pipeline.py) | Fitted featurizer/classifier, conformal candidate set and claim filter | Any later feature or evidence-distribution change needs separate training/calibration and evaluation; do not reuse old coverage claims |
| [evaluation/spatial_protein_claims.py](../evaluation/spatial_protein_claims.py) | Preparation registry; always blocked | Verify and present current claims. Do not turn this adapter into a scientific promotion service |
| [integrations/spatial_proteome.py](../integrations/spatial_proteome.py), [protein_function_evidence.py](../integrations/protein_function_evidence.py) | Sequence/context cache and structure audit | Reuse exact identity/QC; add verified case/region binding and typed structural endpoints |
| [integrations/spatial_alphagenome.py](../integrations/spatial_alphagenome.py) | Offline sequence/context, score semantics, rights and conditioning checks | Bind full variant/track identity and externally verified permission evidence at ingestion; do not trust self-asserted permission flags |
| [workflows/cellgemma_reference.py](../workflows/cellgemma_reference.py) | Strong pinned reference replay and independent decoding checks | Generalize its verification pattern, not its public control identity, to new admissible evidence |
| [workflows/cellgemma_eligibility.py](../workflows/cellgemma_eligibility.py) | Boolean eligibility prerequisites | Resolve every asserted prerequisite to content and reviewer/source evidence before passing the record |
| [workflows/candidate_cellgemma_bridge.py](../workflows/candidate_cellgemma_bridge.py) | Compares response vectors and forms a candidate priority | It checks length, not full gene identity/context, and combines negative docking energy with twice cosine similarity. Exclude that heuristic from this CarePlan integration; no calibrated therapeutic endpoint is established by the arithmetic |

These are inspection findings and requirements, not claims that all existing callers are broken. Keep legacy research experiments versioned. Harden a new boundary without rewriting historical receipts or silently changing their meaning.

## 3. Proposed data flow

```mermaid
flowchart TD
  F[Patient FHIR bundle] --> BASE[Existing validated patient-to-CarePlan workflow]
  BASE --> CP[Unchanged draft CarePlan and existing uncertainty]
  F --> ID[Case, specimen, lesion and decision-time resolver]
  MAN[Explicit manifests and source receipts] --> VERIFY[Content, identity, rights and provenance verification]
  ID --> VERIFY
  VERIFY --> ROUTE{Permitted evidence scope}
  ROUTE -->|Reference or accession only| REF[Separate component reference report]
  ROUTE -->|Verified matched material| ST[Spatial support and assay capability checks]
  ST --> SP[Measured spatial summary with uncertainty]
  VAR[Independently established genotype and transcript] --> B[Boltz sequence and structural-context adapter]
  VAR --> A[AlphaGenome regulatory-evidence adapter]
  CTX[Qualified control expression and intervention context] --> C[CellGemma perturbation-evidence adapter]
  VERIFY --> B
  VERIFY --> A
  VERIFY --> C
  B --> G[Typed claim and uncertainty gate]
  A --> G
  C --> G
  SP --> G
  REF --> OUT[Spatial and molecular research report]
  G --> OUT
  OUT --> PKG[Case output package with separate research section]
  CP --> PKG
  OUT --> GAP[Specific evidence requests and prospective studies]
  OUT -. Later separately evaluated experiment .-> EXP[Spatial-feature and teacher ablation study]
```

Solid arrows are proposed engineering interfaces, not proof that current inputs satisfy their gates. No direct Boltz-to-CellGemma or AlphaGenome-to-CellGemma substitution is assumed. The models answer different questions. Missing mandatory evidence results in a structured unavailable record; the independent baseline workflow continues.

## 4. Shared evidence contract

Propose `talos.patient-spatial-molecular-evidence.v1`, separate from the existing preparation registry. Do not implement an unversioned extension to a broad evidence dictionary.

Required groups:

- **Identity:** source release and study, source donor and protected patient crosswalk reference, specimen/aliquot/block/section, lesion/scan identifiers where available, variant and transcript identity, region identifier plus geometry/support hash. Missing joins are explicit. Never match different studies' "Patient H" labels or use a gene name as a specimen join.
- **Time:** collection time, result-available time, intervention time, decision cutoff, timezone and temporal precision. The scan or biopsy may predate the decision while its result became available later; both must be checked. Unknown time precision cannot prove predecision availability.
- **Endpoint:** endpoint name, units, assay/model provenance, scope, physical support and effective resolution, estimate or null, reason, uncertainty target/kind/level, calibration domain and biological sample count. Gene abundance, RNA alternate fraction, clone fraction, activity and response are distinct.
- **Lineage:** immutable artifact/source/configuration/model/decoder hashes, ordered gene-axis identity where relevant, code version, parent evidence graph, source access class and privacy scope. Hash matches alone are not authorization or biological correctness.
- **Permissions and state:** operation-specific display/processing/comparator/training permissions with verifiable receipts, claim-registry references, scientific status, `clinical_release=false`, and allowed uses. Derived artifacts inherit parent restrictions transitively; cycle or missing-parent detection blocks use.

Separate `verification_status`, `scientific_claim_status`, `case_linkage_status` and `display_scope`. A valid reference can be shown as reference material while its patient linkage is unavailable. A failed attachment must not masquerade as an unavailable biological result from the patient's assay.

Keep raw patient identity and large matrices outside agent prompts. Resolve approved local artifacts through an allowlisted root; reject traversal, symlink escape, undeclared network fetches and credentials in receipts. A changed input, permission, context or model invalidates the dependent report. Select by explicit identity, never latest file timestamp.

## 5. Fortify the three molecular bridges

### Boltz: sequence-specific structural hypotheses

Verify the actual parsed CIF sequence, chain/residue coverage and coordinate QC against the declared isoform and phased variant sequence. Bind ligands, cofactors, PTMs, oligomeric state, MSA/templates, checkpoint, settings and seed. Reuse an exact cache entry; a near match is reference-only. Do not launch folding while composing a CarePlan.

Bind a structure to a region only through a separately evidenced molecular association. Total RNA does not establish a translated isoform, mutant protein abundance or localization. Report unknown abundance and activity. Three cached predictions of different sequences are not three independent conformational samples of the same protein.

Keep structural confidence, predicted binding probability, affinity and experimentally measured function in separate fields. The [official Boltz documentation](https://github.com/jwohlwend/boltz) distinguishes binder probability from an affinity output reported as log10(IC50 in µM). Neither is docking energy in kcal/mol or a demonstrated tissue response. Never sum them with expression similarity to rank therapy. Q2 phosphorylation remains a separate assay endpoint; structural agreement does not qualify Q2 or Q3.

### AlphaGenome: conditional regulatory evidence

Verify genome assembly and reference bases, normalized locus/alleles, transcript/gene mapping, strand, input window, output bin/track coordinates, scorer and cell context. The boundary must compare all these to the case request, in addition to sequence hashes. REF and ALT tracks need the same coordinate/gene support, not merely arrays of equal length. Preserve unsigned AVI/distance values as unsigned; do not convert them to an expression direction.

Freeze provider/model version, generation parameters, conditioning-source identities and available-at-cutoff evidence. AlphaGenome 1 and 2 require separate records; expression-conditioned v2 must not receive the held-out target RNA in an MRI-only test. Distinguish assay-assisted inference from MRI-plus-genotype inference explicitly.

The [current official API terms summary](https://github.com/google-deepmind/alphagenome/blob/main/README.md) restricts training other models with API/Atlas outputs except expressly permitted artifacts/uses. No exception is established here. An embedding, score summary or report derived from a restricted output does not erase the restriction. Verify the actual permission receipt and intended operation; do not promote `terms_verified=true` supplied by an arbitrary caller. Do not send patient sequences or contexts to a provider without the applicable egress/consent boundary.

### CellGemma: context-specific perturbation hypotheses

The [official inference guide](https://gemma.ai/models/cellgemma/inference/) describes a residual prediction followed by a dataset-specific expression decoder, using a control and a mean-shift baseline. Preserve these as separate artifacts. Check prompt bytes/token IDs, generation settings and termination, model/tokenizer version, decoder/config/weights, ordered gene IDs, baseline provenance and preprocessing. For every decoded output, recompute the declared relationship between control, baseline, residual and final expression; do not treat ranked tokens as numerical fold changes.

A 14,873-feature spatial section is not the fixed 19,720-gene Tahoe axis checked by the current local feature helper. Equal vector length is also insufficient: validate ordered identifiers, duplicates, mapping version, missing genes and exact scale. Do not zero-pad unknown genes or assume a generic log transform yields Tahoe compatibility. Any new conversion/decoder needs independent validation in its own domain.

A spot is a cell mixture. Bulk/spot expression must not be presented as an observed single-cell control. A future deconvolution arm must retain joint composition uncertainty and validate transfer to the chosen decoder. Where aggregation is justified, aggregate on the scientifically appropriate scale before transforming; averaging log values is not an automatic mixture model. Keep this arm blocked for SPA119's unresolved units.

Bind the exact perturbation: chemical identity, concentration with units, exposure/duration support, cell context and control definition. A taxane class label is not paclitaxel identity or a combination regimen. A gene knockdown is not a missense mutation. Predicted effects from AlphaGenome or Boltz do not create an observed CellGemma baseline or a supported intervention.

The [model card](https://huggingface.co/google/cellgemma-e4b) limits CellGemma to research and requires experimental validation. Keep its output outside patient-care decisions. Compare future eligible research predictions against control/no-change and mean-shift baselines, using independent assay observations. Generation variability is not calibrated biological uncertainty.

## 6. CarePlan attachment and promotion boundaries

Proposed optional interface: `plan_patient(..., molecular_evidence_manifest=None, molecular_mode="shadow")`. This is a future signature, not implemented. After existing finalization and field audit, append `workflows.spatial_molecular_research`, with a separate uncertainty record and source references. An absent manifest preserves legacy output behavior; an invalid optional manifest yields a recorded integration error without changing baseline therapies. Avoid a second LLM call in phase one: render a deterministic, bounded report from verified facts.

Phase-one research records must not populate diagnosis, clinical biomarker criteria, medication/dose, treatment ranking or therapy evidence lists. Do not map model predictions into measured FHIR Observations. Use the existing case output sidecar first. If a later FHIR research-document attachment is required, define its profile, subject/specimen references, provenance and research label explicitly and test it separately; do not invent unvalidated extensions here.

The existing agent evidence source-type filter alone is insufficient protection: exposing a report in prompts can still alter synthesis. Shadow output stays outside those prompts. A future read-only research tool requires a separate allowlist of claims and a deterministic post-generation scope check; instructions such as "research only" are not an enforcement mechanism. Treat external annotations as untrusted data.

Do not multiply the three teachers' confidence scores into one probability. They may share training sources, priors and observations. Retain each uncertainty source and dependency, plus registration, sampling, mixture and model-discrepancy uncertainty. Missing calibration remains unknown.

## 7. Implementation work packages

| Order / owner | Goal and subgoals | Deliverable / boundary |
|---|---|---|
| P0 identity/contracts | Define the shared schema; verify receipt DAG, source joins, time cutoff and scoped permissions; map SPA119 into reference-only status | Proposed `data/spatial_mri/patient_evidence.py` and focused fixtures; no accession reassessment |
| P0 bridge owners | Wrap the existing Boltz and AlphaGenome validators; add a content-backed CellGemma receipt validator based on reference replay; keep models separately typed | Proposed `integrations/patient_molecular_evidence.py`; no new network/GPU calls or model fitting |
| P1 workflow owner | Compose the deterministic shadow report, isolate it from agent/classifier inputs, attach it after existing CarePlan finalization | Proposed `workflows/patient_spatial_evidence.py`; narrow optional entrypoint change |
| P1 validation owner | Own independent invalid/mismatched fixtures, baseline invariance and cache/permissions regression | New outer tests and recorded checks; reuse current SPA119/registry suites without rewriting receipts |
| P2 research owner | Freeze measured endpoint, donor/batch splits, negative controls and teacher ablations; assess domain shift and interval calibration | Protocol only until eligible data and execution scope exist; current nine claims stay blocked |

Suggested first milestone: run an offline mock patient workflow with the existing sanitized SPA119 receipts as **reference-only** evidence. The expected result is an unchanged CarePlan plus an informative accession/limitations report. It must not pretend to reprocess deleted matrices. Also exercise independent synthetic engineering fixtures for a matched-specimen path; those fixtures never qualify real evidence.

For later studies, compare baseline, spatial-only, and each eligible teacher contribution on identical examples. Hold donors together, fit preprocessing on training data, respect time cutoffs, and separate external validation. Recalibrate both the treatment-set model and claim filtering if their inputs/distribution change. Do not select modalities based on favorable held-out results; report unavailable coverage and whether a mean-shift or simple context model wins.

## 8. Required acceptance tests

All cases below are specified future tests, not observed passes.

| ID | Test and required outcome |
|---|---|
| PC-01 | No optional manifest: baseline result behavior preserved |
| PC-02 | Reference-only SPA119 attachment: no patient/lesion/MRI join inferred; nine scientific claims remain blocked |
| PC-03 | Valid shadow attachment: identical therapy options, ordering, eligibility, classifier inputs and baseline prompts under deterministic replay |
| PC-04 | Unknown/mismatched specimen or reused patient label across studies: patient linkage rejected |
| PC-05 | Collection predates cutoff but result arrives afterward, or timing is insufficiently precise: decision-time use blocked |
| PC-06 | Tampered/resealed receipt, unsupported schema, changed parent/context/permissions or cyclic lineage: verification fails |
| PC-07 | Path traversal, symlink escape, secret-bearing receipt or instruction text in metadata: no unintended access, egress or instruction execution |
| PC-08 | Different isoform/phasing/chain/ligand or wrong parsed sequence: exact Boltz reuse rejected |
| PC-09 | pLDDT/binding probability/IC50/docking-energy substitution: endpoint/unit validator rejects functional or treatment inference |
| PC-10 | Equal-length AlphaGenome tracks with different genomic bins or genes, or wrong REF/ALT identity: paired comparison rejected |
| PC-11 | Unsigned teacher effect remains unsigned; forbidden target conditioning blocks the relevant evaluation mode |
| PC-12 | Self-asserted training permission without matching source evidence, or restricted ancestor renamed as an embedding: training stays blocked |
| PC-13 | Same-length permuted CellGemma axes or different normalization/decoder/baseline: comparison rejected |
| PC-14 | SPA119 integer matrix with unknown units, missing genes or spot-to-cell substitution: no Tahoe-compatible control inferred |
| PC-15 | Wrong candidate/dose/context, unsupported regimen or missense-as-knockdown: perturbation linkage rejected |
| PC-16 | Independent decoder arithmetic verifies residual versus mean-shift and control; truncated/invalid token output cannot masquerade as a complete result |
| PC-17 | Reference control replay attached to another patient: remains reference-only; no observed patient response emitted |
| PC-18 | Missing uncertainty and out-of-support regions remain unavailable through JSON/report serialization; no zero filling or fabricated confidence |
| PC-19 | Modified optional report cannot alter CarePlan clinical fields or bypass deferral; predicted evidence cannot satisfy measured eligibility criteria |
| PC-20 | Patient-H sections or shared assay controls span evaluation splits: leakage rejected; changing molecular features invalidates reuse of old calibration claims |

Existing regression anchors: `tests/test_hest_spa119_receipt_gate.py`, `tests/test_spatial_protein_claim_registry.py`, `tests/test_spatial_mri_readiness.py`, plus relevant existing patient, molecular and CellGemma tests discovered at implementation time. Record actual commands/results; documentation coverage is not execution evidence. Avoid forcing ignored assay data into Git.

## 9. Completion and next decision

Deliver exact changed files in both repositories, input/output hashes, contract versions, tests, privacy/egress behavior, invariance evidence, known blockers and source citations. Preserve the unrelated modified Q2 handoff and existing documentation. No author contact, new dataset download, worker recreation, deployment or new folding/training is implied by this plan.

The next engineering decision is whether the offline shadow report meets PC-01 through PC-20. The next scientific decision remains whether new admissible evidence supports one named claim. These are separate decisions: useful integration can be completed while the scientific gates correctly remain blocked.
