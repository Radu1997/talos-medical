# Complete src class reference

This reference documents every syntactically declared Python class found in the source inventory, including nested classes. It preserves runtime code. It supplements existing docstrings with source-derived interface, field, method, return, exception and call documentation; it does not invent semantic guarantees.

## Coverage

- Files inventoried: 424 (excluding Git internals, Python bytecode caches and this generated reference).
- Python files: 404.
- Classes documented: 174.
- Modules containing classes: 98.
- Parse failures: 0.

Non-Python files are inventoried, not interpreted as Python classes. Existing Markdown is retained. Static analysis cannot enumerate classes manufactured dynamically at runtime.

## Navigation

[Complete file inventory](FILE-INVENTORY.md) · [Documentation flowchart](FLOWCHART.md)

| Module | Classes | Reference |
|---|---:|---|
| `onkorag\agent\careplan_field_tree.py` | 1 | [onkorag__agent__careplan_field_tree.py.md](onkorag__agent__careplan_field_tree.py.md) |
| `onkorag\agent\core.py` | 5 | [onkorag__agent__core.py.md](onkorag__agent__core.py.md) |
| `onkorag\agent\mock.py` | 1 | [onkorag__agent__mock.py.md](onkorag__agent__mock.py.md) |
| `onkorag\agent\plan.py` | 2 | [onkorag__agent__plan.py.md](onkorag__agent__plan.py.md) |
| `onkorag\agent\protocol.py` | 1 | [onkorag__agent__protocol.py.md](onkorag__agent__protocol.py.md) |
| `onkorag\agent\seeds.py` | 3 | [onkorag__agent__seeds.py.md](onkorag__agent__seeds.py.md) |
| `onkorag\agent\tools.py` | 9 | [onkorag__agent__tools.py.md](onkorag__agent__tools.py.md) |
| `onkorag\clinical\eligibility.py` | 3 | [onkorag__clinical__eligibility.py.md](onkorag__clinical__eligibility.py.md) |
| `onkorag\clinical\patient_state.py` | 2 | [onkorag__clinical__patient_state.py.md](onkorag__clinical__patient_state.py.md) |
| `onkorag\conformal\adaptive_domains.py` | 1 | [onkorag__conformal__adaptive_domains.py.md](onkorag__conformal__adaptive_domains.py.md) |
| `onkorag\conformal\claims.py` | 1 | [onkorag__conformal__claims.py.md](onkorag__conformal__claims.py.md) |
| `onkorag\conformal\dose.py` | 1 | [onkorag__conformal__dose.py.md](onkorag__conformal__dose.py.md) |
| `onkorag\conformal\monitor.py` | 1 | [onkorag__conformal__monitor.py.md](onkorag__conformal__monitor.py.md) |
| `onkorag\conformal\split.py` | 1 | [onkorag__conformal__split.py.md](onkorag__conformal__split.py.md) |
| `onkorag\core\config.py` | 16 | [onkorag__core__config.py.md](onkorag__core__config.py.md) |
| `onkorag\core\domain.py` | 3 | [onkorag__core__domain.py.md](onkorag__core__domain.py.md) |
| `onkorag\data\fixtures.py` | 1 | [onkorag__data__fixtures.py.md](onkorag__data__fixtures.py.md) |
| `onkorag\data\spatial_mri\contract.py` | 1 | [onkorag__data__spatial_mri__contract.py.md](onkorag__data__spatial_mri__contract.py.md) |
| `onkorag\development\cohort_executor.py` | 1 | [onkorag__development__cohort_executor.py.md](onkorag__development__cohort_executor.py.md) |
| `onkorag\development\cohort_runtime.py` | 1 | [onkorag__development__cohort_runtime.py.md](onkorag__development__cohort_runtime.py.md) |
| `onkorag\development\compiler.py` | 1 | [onkorag__development__compiler.py.md](onkorag__development__compiler.py.md) |
| `onkorag\development\controller.py` | 1 | [onkorag__development__controller.py.md](onkorag__development__controller.py.md) |
| `onkorag\development\harness_config.py` | 2 | [onkorag__development__harness_config.py.md](onkorag__development__harness_config.py.md) |
| `onkorag\development\local_cohort_handlers.py` | 1 | [onkorag__development__local_cohort_handlers.py.md](onkorag__development__local_cohort_handlers.py.md) |
| `onkorag\development\specialists.py` | 2 | [onkorag__development__specialists.py.md](onkorag__development__specialists.py.md) |
| `onkorag\development\supervisor.py` | 2 | [onkorag__development__supervisor.py.md](onkorag__development__supervisor.py.md) |
| `onkorag\development\tissue_sim.py` | 1 | [onkorag__development__tissue_sim.py.md](onkorag__development__tissue_sim.py.md) |
| `onkorag\development\tissue_sim_3d.py` | 1 | [onkorag__development__tissue_sim_3d.py.md](onkorag__development__tissue_sim_3d.py.md) |
| `onkorag\encoders\base.py` | 1 | [onkorag__encoders__base.py.md](onkorag__encoders__base.py.md) |
| `onkorag\encoders\genomics.py` | 4 | [onkorag__encoders__genomics.py.md](onkorag__encoders__genomics.py.md) |
| `onkorag\encoders\huggingface.py` | 1 | [onkorag__encoders__huggingface.py.md](onkorag__encoders__huggingface.py.md) |
| `onkorag\encoders\patient.py` | 2 | [onkorag__encoders__patient.py.md](onkorag__encoders__patient.py.md) |
| `onkorag\encoders\precomputed.py` | 1 | [onkorag__encoders__precomputed.py.md](onkorag__encoders__precomputed.py.md) |
| `onkorag\imaging\breast_tissue_properties.py` | 1 | [onkorag__imaging__breast_tissue_properties.py.md](onkorag__imaging__breast_tissue_properties.py.md) |
| `onkorag\imaging\spatial_mechanistic.py` | 1 | [onkorag__imaging__spatial_mechanistic.py.md](onkorag__imaging__spatial_mechanistic.py.md) |
| `onkorag\integrations\drug_models.py` | 4 | [onkorag__integrations__drug_models.py.md](onkorag__integrations__drug_models.py.md) |
| `onkorag\integrations\generanno.py` | 1 | [onkorag__integrations__generanno.py.md](onkorag__integrations__generanno.py.md) |
| `onkorag\integrations\http.py` | 1 | [onkorag__integrations__http.py.md](onkorag__integrations__http.py.md) |
| `onkorag\integrations\physics_adapters.py` | 3 | [onkorag__integrations__physics_adapters.py.md](onkorag__integrations__physics_adapters.py.md) |
| `onkorag\integrations\physics_env.py` | 2 | [onkorag__integrations__physics_env.py.md](onkorag__integrations__physics_env.py.md) |
| `onkorag\integrations\surrogate.py` | 1 | [onkorag__integrations__surrogate.py.md](onkorag__integrations__surrogate.py.md) |
| `onkorag\integrations\variant_structure.py` | 1 | [onkorag__integrations__variant_structure.py.md](onkorag__integrations__variant_structure.py.md) |
| `onkorag\integrations\vultr_boltz_lifecycle.py` | 3 | [onkorag__integrations__vultr_boltz_lifecycle.py.md](onkorag__integrations__vultr_boltz_lifecycle.py.md) |
| `onkorag\labs\model.py` | 1 | [onkorag__labs__model.py.md](onkorag__labs__model.py.md) |
| `onkorag\labs\sources.py` | 1 | [onkorag__labs__sources.py.md](onkorag__labs__sources.py.md) |
| `onkorag\learning\adversarial.py` | 1 | [onkorag__learning__adversarial.py.md](onkorag__learning__adversarial.py.md) |
| `onkorag\learning\environment.py` | 2 | [onkorag__learning__environment.py.md](onkorag__learning__environment.py.md) |
| `onkorag\learning\similarity.py` | 2 | [onkorag__learning__similarity.py.md](onkorag__learning__similarity.py.md) |
| `onkorag\learning\subprompt_policy.py` | 1 | [onkorag__learning__subprompt_policy.py.md](onkorag__learning__subprompt_policy.py.md) |
| `onkorag\learning\workflow.py` | 1 | [onkorag__learning__workflow.py.md](onkorag__learning__workflow.py.md) |
| `onkorag\model\classifier.py` | 1 | [onkorag__model__classifier.py.md](onkorag__model__classifier.py.md) |
| `onkorag\model\features.py` | 1 | [onkorag__model__features.py.md](onkorag__model__features.py.md) |
| `onkorag\model\viability.py` | 1 | [onkorag__model__viability.py.md](onkorag__model__viability.py.md) |
| `onkorag\planning\pipeline.py` | 1 | [onkorag__planning__pipeline.py.md](onkorag__planning__pipeline.py.md) |
| `onkorag\privacy\audit.py` | 1 | [onkorag__privacy__audit.py.md](onkorag__privacy__audit.py.md) |
| `onkorag\privacy\consent.py` | 1 | [onkorag__privacy__consent.py.md](onkorag__privacy__consent.py.md) |
| `onkorag\privacy\egress.py` | 2 | [onkorag__privacy__egress.py.md](onkorag__privacy__egress.py.md) |
| `onkorag\privacy\pseudonym.py` | 1 | [onkorag__privacy__pseudonym.py.md](onkorag__privacy__pseudonym.py.md) |
| `onkorag\public\gdc.py` | 1 | [onkorag__public__gdc.py.md](onkorag__public__gdc.py.md) |
| `onkorag\public\mapping.py` | 1 | [onkorag__public__mapping.py.md](onkorag__public__mapping.py.md) |
| `onkorag\rag\corpus.py` | 1 | [onkorag__rag__corpus.py.md](onkorag__rag__corpus.py.md) |
| `onkorag\rag\entailment.py` | 2 | [onkorag__rag__entailment.py.md](onkorag__rag__entailment.py.md) |
| `onkorag\rag\generator.py` | 2 | [onkorag__rag__generator.py.md](onkorag__rag__generator.py.md) |
| `onkorag\rag\llm.py` | 3 | [onkorag__rag__llm.py.md](onkorag__rag__llm.py.md) |
| `onkorag\rag\pubmed.py` | 1 | [onkorag__rag__pubmed.py.md](onkorag__rag__pubmed.py.md) |
| `onkorag\rag\retriever.py` | 2 | [onkorag__rag__retriever.py.md](onkorag__rag__retriever.py.md) |
| `onkorag\rendering\session.py` | 4 | [onkorag__rendering__session.py.md](onkorag__rendering__session.py.md) |
| `onkorag\reporting\models.py` | 2 | [onkorag__reporting__models.py.md](onkorag__reporting__models.py.md) |
| `onkorag\research\adaptive_investigation.py` | 2 | [onkorag__research__adaptive_investigation.py.md](onkorag__research__adaptive_investigation.py.md) |
| `onkorag\research\careplan_harness.py` | 2 | [onkorag__research__careplan_harness.py.md](onkorag__research__careplan_harness.py.md) |
| `onkorag\research\elastic_bulk.py` | 1 | [onkorag__research__elastic_bulk.py.md](onkorag__research__elastic_bulk.py.md) |
| `onkorag\research\execution_journal.py` | 1 | [onkorag__research__execution_journal.py.md](onkorag__research__execution_journal.py.md) |
| `onkorag\research\field_policy.py` | 2 | [onkorag__research__field_policy.py.md](onkorag__research__field_policy.py.md) |
| `onkorag\research\hypothesis_policy.py` | 2 | [onkorag__research__hypothesis_policy.py.md](onkorag__research__hypothesis_policy.py.md) |
| `onkorag\research\inference_checkpoint.py` | 1 | [onkorag__research__inference_checkpoint.py.md](onkorag__research__inference_checkpoint.py.md) |
| `onkorag\research\longitudinal_context.py` | 1 | [onkorag__research__longitudinal_context.py.md](onkorag__research__longitudinal_context.py.md) |
| `onkorag\research\mii_torch.py` | 1 | [onkorag__research__mii_torch.py.md](onkorag__research__mii_torch.py.md) |
| `onkorag\research\outcome_training.py` | 2 | [onkorag__research__outcome_training.py.md](onkorag__research__outcome_training.py.md) |
| `onkorag\research\parallel_cases.py` | 1 | [onkorag__research__parallel_cases.py.md](onkorag__research__parallel_cases.py.md) |
| `onkorag\research\patient_drug_lookup.py` | 1 | [onkorag__research__patient_drug_lookup.py.md](onkorag__research__patient_drug_lookup.py.md) |
| `onkorag\research\scientific_method.py` | 3 | [onkorag__research__scientific_method.py.md](onkorag__research__scientific_method.py.md) |
| `onkorag\research\slide_vae.py` | 1 | [onkorag__research__slide_vae.py.md](onkorag__research__slide_vae.py.md) |
| `onkorag\research\structured_regimen.py` | 1 | [onkorag__research__structured_regimen.py.md](onkorag__research__structured_regimen.py.md) |
| `onkorag\research\studies.py` | 2 | [onkorag__research__studies.py.md](onkorag__research__studies.py.md) |
| `onkorag\research\study_api.py` | 2 | [onkorag__research__study_api.py.md](onkorag__research__study_api.py.md) |
| `onkorag\research\training_context.py` | 1 | [onkorag__research__training_context.py.md](onkorag__research__training_context.py.md) |
| `onkorag\research\variant_vae.py` | 1 | [onkorag__research__variant_vae.py.md](onkorag__research__variant_vae.py.md) |
| `onkorag\toxicity\faers.py` | 1 | [onkorag__toxicity__faers.py.md](onkorag__toxicity__faers.py.md) |
| `onkorag\training\careplan_reward.py` | 1 | [onkorag__training__careplan_reward.py.md](onkorag__training__careplan_reward.py.md) |
| `onkorag\training\field_scores.py` | 1 | [onkorag__training__field_scores.py.md](onkorag__training__field_scores.py.md) |
| `onkorag\transfer\model.py` | 1 | [onkorag__transfer__model.py.md](onkorag__transfer__model.py.md) |
| `onkorag\workflows\bridge_store.py` | 4 | [onkorag__workflows__bridge_store.py.md](onkorag__workflows__bridge_store.py.md) |
| `onkorag\workflows\cellgemma_replay.py` | 1 | [onkorag__workflows__cellgemma_replay.py.md](onkorag__workflows__cellgemma_replay.py.md) |
| `onkorag\workflows\chemotherapy.py` | 2 | [onkorag__workflows__chemotherapy.py.md](onkorag__workflows__chemotherapy.py.md) |
| `onkorag\workflows\cohort_bridge.py` | 1 | [onkorag__workflows__cohort_bridge.py.md](onkorag__workflows__cohort_bridge.py.md) |
| `onkorag\workflows\radiotherapy.py` | 2 | [onkorag__workflows__radiotherapy.py.md](onkorag__workflows__radiotherapy.py.md) |
| `onkorag\workflows\radiotherapy_care.py` | 1 | [onkorag__workflows__radiotherapy_care.py.md](onkorag__workflows__radiotherapy_care.py.md) |
| `onkorag\workflows\trajectory_harness.py` | 1 | [onkorag__workflows__trajectory_harness.py.md](onkorag__workflows__trajectory_harness.py.md) |

## Parse exceptions
