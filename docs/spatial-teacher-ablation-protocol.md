# Teacher incremental-value ablation protocol

Status: frozen design for a later measured, rights-cleared task. No AlphaGenome/Boltz call, distillation, folding or training is authorized by this document. Current cached structures remain exploratory hypotheses.

## Prerequisite

First freeze one measured endpoint, its context and physical support, admissible inputs, independent evaluation units and rights. Candidates include a qualified Q2 molecular contrast or a real section-level gene-expression endpoint; these are separate tasks and cannot donate eligibility to each other. No teacher comparison is scientifically evaluable on the current zero-measured-ST example.

## Arms evaluated on identical eligible examples

| Arm | Allowed information |
|---|---|
| Context/sequence baseline | Declared context and sequence features available at inference; a functioning baseline is mandatory |
| Structure arm | Baseline plus pinned sequence/context-specific Boltz artifacts with documented output semantics and permitted use |
| AlphaGenome arm | Baseline plus pinned version/scorer/REF–ALT direction and permitted regulatory outputs, only when rights allow |
| Combined arm | Baseline plus all eligible teacher arms, with shared dependencies retained |
| Shuffled-feature control | Teacher features permuted within the training pipeline only, preserving the evaluation split and testing whether apparent value is spurious |
| Confidence/missingness control | Confidence and artifact-presence features without treating them as molecular function; missing teacher is not neutral biology |

Do not use pLDDT, delta-pLDDT, binding probability or affinity as a generic expression, phosphorylation, growth or tissue-effect conversion. Pin sequence/isoform/haplotype, chains/partners/ligands, model/provider/version, weights or output hashes, conditioning inputs, score units/direction and all permissions. Software and output rights are separate.

## Leakage and evaluation

1. Group every visit, section, patch, lysate and shared preprocessing dependency by independent patient/donor for patient prediction; use independent batch/context/variant splits for assay claims.
2. Fit normalization, feature selection and imputation on training data only. Keep target RNA out of MRI-only inference and teacher conditioning, including user-supplied expression context.
3. Record teacher-training overlap where known; unknown overlap remains a limitation. Check cross-release duplicates before splitting.
4. Freeze callable regions, QC, baselines, primary metric, interval target, abstention policy and minimum useful improvement before test outcomes. Justify evaluation sample size/precision; if inadequate, return `inconclusive`.
5. Evaluate all arms on the same eligible examples and support. No post-hoc filtering for apparent improvement, all-abstention wins, or unbounded intervals presented as calibrated coverage.
6. Report incremental metric with patient/donor/batch-clustered uncertainty, width, supported coverage, error and resource cost. Negative or null teacher utility is an acceptable result.

## Gates

Prohibited outputs, wrong sequence/context, target-conditioned inputs, shared-donor leakage, or confidence-only function shortcuts block the affected arm. A single V777L/control comparison cannot establish general value across variants. Teacher incremental value cannot itself promote Q2, Q3, MRI registration, patient transfer or clinical claims.

**Current status:** design complete; measured endpoint and rights prerequisites unresolved; biological evaluation `not_run`.
