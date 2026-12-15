# How data flows through OnkoRAG

Source-grounded architecture overview, 14 December 2026. OnkoRAG has several related entry points, not a single pipeline that automatically turns a protein into a patient treatment. The diagram groups stages by responsibility; the detailed diagrams distinguish direct connections from separately gated research workflows.

![OnkoRAG data flow](onkorag-data-flow.svg)

## 1. Patient bundle to draft CarePlan

The patient workflow starts with a FHIR bundle and an explicitly supplied reference dataset. It checks identity and prevents known training/calibration donor overlap. The agent obtains a calibrated candidate set, gathers evidence and filters claims. Structured patient findings and source criteria determine eligibility. Unsupported options lead to deferral rather than an invented answer.

```mermaid
flowchart TD
  F[Patient FHIR bundle] --> V[Validate bundle and patient references]
  V --> P[Strip target labels and pseudonymize]
  R[Explicit reference dataset] --> S[Train and calibration partitions]
  S --> M[Build fitted and calibrated research agent]
  P --> O[Check known donor overlap with reference data]
  S --> O
  O --> A[Agent processes patient]
  M --> A
  A --> C[Conformal candidate treatment set]
  C --> E[Evidence retrieval and agent synthesis]
  L[Supplied evidence and optional PubMed corpus] --> E
  E --> K[Filter unsupported claims]
  V --> PS[Structured patient state]
  PS --> G[Evaluate source-based eligibility]
  K --> G
  G --> D{Supported eligible options?}
  D -->|Yes| Q[Rank retained options]
  D -->|No| N[Defer and expose missing findings]
  Q --> OUT[Draft FHIR CarePlan and text]
  N --> OUT
  OUT --> U[Separate uncertainty and audit outputs]
```

Implementation anchors: [patient entry point](../app/entrypoint.py), [agent](../agent/core.py), [planning pipeline](../planning/pipeline.py), [final formatting](../workflows/careplan.py). The classifier concerns received-treatment labels; its statistical coverage does not establish treatment benefit. Optional study results retain their population scope.

## 2. Cohort job to reconstruction, treatment evidence and research

This is the explicit bridge between the renderer, treatment adapter and research publication. Stable study/patient/specimen identifiers and volume hashes carry the relationship between stages. The bridge can adopt an existing reconstruction or execute a local reconstruction recipe. Matching evidence is required for treatment endpoints.

```mermaid
flowchart TD
  J[Versioned cohort job] --> H[Bridge worker and persistent stage receipts]
  H --> I{Renderer input}
  I -->|Saved run or session| V[Verify saved artifacts]
  I -->|Recipe and local source data| R[Reconstruction and optional calibration]
  R --> V
  V --> D[Specimen-linked volume and region descriptors]
  D --> T[Assess retrospective treatment endpoints]
  EC[Local treatment evidence catalog] --> T
  D --> PUB[Publish research documents]
  T --> PUB
  B[Existing cohort studies and FHIR artifacts] --> PUB
  PUB --> IDX[Elasticsearch-compatible bulk artifacts]
  PUB --> RET[Local scoped retrieval and replay]
  RET --> A[Cited answers and hypotheses]
  RET --> GAP[Specific missing-evidence requests]
  GAP --> EQ[Prioritized experiment queue]
  EQ -. Independent acquisition required .-> EC
```

Implementation anchors: [cohort bridge](../workflows/cohort_bridge.py), [renderer adapter](../workflows/renderer_bridge.py), [treatment adapter](../workflows/treatment_bridge.py), [research publication](../workflows/research_bridge.py). Producing Elasticsearch-compatible files is distinct from importing them into a running index. Input fingerprints permit reuse and invalidate changed dependencies; failed updates need not destroy the last successfully published result.

## 3. Spatial RNA and protein-to-tissue research

These branches are separate experiments. The current I-SPY1 example combines measured MRI with simulated RNA. Cached folds supply structural hypotheses. Q2 software processes qualified molecular acquisitions when available; the current real acquisition remains blocked. Dashed arrows below are future scientific links, not established patient-level predictions.

```mermaid
flowchart TD
  MRI[Measured MRI and annotated tumor mask] --> GEO[Hash checks and physical coordinate mapping]
  GEO --> SYN[Transport and biochemical simulation]
  REF[Declared population reference priors] --> SYN
  SYN --> RNA[Synthetic spatial RNA counts and spot coordinates]
  RNA --> MAP[Overlay on unchanged measured MRI]
  SEQ[Reference sequences and cached protein CIFs] --> AUD[Sequence and structure audit]
  AUD --> EX[Reference structure explorer]
  RNA --> LINK[Explicit synthetic region linkage]
  EX --> LINK
  LINK --> SC[Assumed activity, abundance and context]
  SC --> TI[Tissue scenario with joint uncertainty draws]
  TI --> VIEW[Scenario maps, intervals and provenance]
  MRI --> VIEW
  RAW[Real raw HER2 assay acquisition] --> QC[Q2 provenance, pairing and quantitative QC]
  QC --> MEAS[Relative phosphorylation and measurement uncertainty]
  MEAS -. Requires matched longitudinal observations .-> CELL[Q3 cell behavior calibration]
  CELL -. Requires independent tissue validation .-> TISSUE[Calibrated tissue model]
  TISSUE -. Requires acquisition-specific validation .-> SIGNAL[MRI signal prediction]
  ST[Real spatial RNA and independently established variants] -. Requires actual matched material .-> REG[Section-to-MRI registration and uncertainty]
  REG -. Requires assay coverage and validation .-> REAL[Registered molecular measurement map]
```

Implementation anchors: [synthetic ST workflow](../workflows/ispy1_synthetic_st.py), [registration](../imaging/spatial_mri_registration.py), [allele measurement contracts](../model/spatial_alleles.py), [protein/tissue workflow](../workflows/protein_tissue_bridge.py), [Q2 workflow](../workflows/qualify_erbb2_phosphorylation.py). See [current progress and limitations](spatial-protein-progress-2026-12-14.md).

AlphaGenome and Boltz belong to the molecular evidence layer: [regulatory evidence adapter](../integrations/spatial_alphagenome.py) and [structure adapter](../integrations/spatial_proteome.py). Their artifacts require identity, context, version and permitted-use checks. Neither supplies missing patient measurements. The delivered synthetic ST example accepted zero teacher regulatory/structural expression effects.

## 4. Where the development harness fits

The harness controls execution; scientific modules own calculations. This control flow is distinct from biological data flow.

```mermaid
flowchart LR
  G[Goal and bounded evidence] --> S[Supervisor and specialist routing]
  S --> C[Implementation contract]
  C --> E[Executor]
  E --> T[Code checks and independent tests]
  T --> R[Recorded result and artifact receipts]
  R --> S
  T -->|Failure| F[Bounded retry or blocked status]
  F --> S
```

See [harness responsibilities and integration design](../../../docs/source/development-integration.md). A successful software task does not promote biological qualification. Identity, provenance, source permissions, uncertainty, independent validation and reproducibility cross all three scientific workflows.

## Reading the map

- **Measured inputs:** observations from an actual patient, specimen, assay or acquisition.
- **Derived outputs:** transformations whose meaning and uncertainty depend on those inputs.
- **Model/scenario outputs:** predictions or authored simulations, explicitly labeled as such.
- **Blocked endpoints:** missing evidence remains visible; unrelated observations cannot fill the gap.

This is a static architectural review, not a live-service health check. The project configuration also declares `onkorag.app.cli:main`, but `app/cli.py` is absent in this checkout; that advertised command is therefore not presented here as a verified functioning entry point. The inspected patient entry point and workflow modules are linked above. No services or model jobs were started to create this diagram.
