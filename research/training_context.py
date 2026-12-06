"""Bounded, audited prompt packing for prototype training on a 4096-token server."""

import copy, hashlib, json, time
from pathlib import Path
from onkorag.integrations.http import ProviderError


class BoundedTrainingLLM:
    def __init__(self, llm, tokenizer, audit, progress):
        self.llm, self.tokenizer, self.audit, self.progress = llm, tokenizer, Path(audit), progress

    def count(self, system, payload):
        # Count the actual prompt; text fields do not request JSON.
        return len(
            self.tokenizer.apply_chat_template(
                [
                    {'role': 'system', 'content': system},
                    {
                        'role': 'user',
                        'content': '### TASK\n'
                        + json.dumps(payload, separators=(',', ':'), ensure_ascii=False),
                    },
                ],
                add_generation_prompt=True,
                enable_thinking=False,
                return_dict=True,
            )['input_ids']
        )

    def complete_text(self, system, user):
        return self._complete(system, user, text_mode=True)

    def complete_json(self, system, user):
        return self._complete(system, user, text_mode=False)

    def _complete(self, system, user, *, text_mode):
        payload = json.loads(user.split('### TASK\n', 1)[-1])
        payload = copy.deepcopy(payload)
        # Hypotheses are asked field by field to avoid an oversized 48-field request/output.
        if len(payload.get('field_seeds', [])) > 1:
            rows = []
            for seed in payload['field_seeds']:
                part = {**payload, 'field_seeds': [seed]}
                part['current_careplan_field_state'] = {
                    seed['field']: payload.get('current_careplan_field_state', {}).get(seed['field'])
                }
                rows.extend(self.complete_json(system, '### TASK\n' + json.dumps(part)).get('fields', []))
            return {'fields': rows}
        # Design one study per request; duplicate hypotheses/full CarePlan overwhelmed
        # the old packer because those keys were not in its reduction allowlist.
        if 'available_variables' in payload and 'hypotheses' in payload:
            hypotheses = payload.get('hypotheses') or []
            if not hypotheses:
                return {'designs': []}
            if len(hypotheses) > 1:
                designs = []
                for hypothesis in hypotheses:
                    part = {**payload, 'hypotheses': [hypothesis]}
                    part.pop('careplan_hypotheses', None)
                    field = hypothesis.get('field')
                    part['current_careplan_field_state'] = {
                        field: payload.get('current_careplan_field_state', {}).get(field)
                    }
                    result = self.complete_json(system, '### TASK\n' + json.dumps(part))
                    designs.extend(result.get('designs', []))
                return {'designs': designs}
            hypothesis = hypotheses[0]
            payload.pop('careplan_hypotheses', None)
            payload.update(field=hypothesis.get('field'), request_stage='study_design')
            payload['current_careplan_field_state'] = {
                hypothesis.get('field'): payload.get('current_careplan_field_state', {}).get(
                    hypothesis.get('field')
                )
            }
        self.progress(
            request_field=payload.get('field'),
            request_status='packing',
            request_stage=payload.get('request_stage', 'text' if text_mode else 'structured_study'),
            hypothesis_component=payload.get('hypothesis_component'),
            retry_reason=None,
        )
        if text_mode and payload.get('request_stage') in {'field_draft', 'investigation'}:
            # Keep the actual question and normalized patient state. Bound auxiliary
            # histories independently instead of discarding clinical context wholesale.
            def bounded(value, depth=0):
                if isinstance(value, str):
                    return value if len(value) <= 700 else value[:700] + ' [excerpt; remainder omitted]'
                if isinstance(value, list):
                    return [bounded(v, depth + 1) for v in value[:6]] + (
                        [{'omitted_items': len(value) - 6}] if len(value) > 6 else []
                    )
                if isinstance(value, dict):
                    return {
                        k: bounded(v, depth + 1)
                        for k, v in value.items()
                        if k not in {'raw_answer', 'features', 'probabilities', 'embedding', 'graph_nodes'}
                    }
                return value

            facts = copy.deepcopy(payload.get('state', {}))
            if isinstance(facts, dict) and isinstance(facts.get('receptor_assessment'), dict):
                report = facts['receptor_assessment']
                facts['receptor_assessment'] = {
                    k: report[k] for k in ('ER', 'PR', 'HER2', 'gaps', 'limitations') if k in report
                }
            if isinstance(facts, dict) and isinstance(facts.get('regimen_context'), dict):
                context = facts['regimen_context']
                facts['regimen_context'] = {
                    k: context[k]
                    for k in ('extent', 'setting', 'menopause', 'high_risk', 'clinical_review')
                    if k in context
                }
                facts['regimen_context']['provenance_scope'] = (
                    'Synthetic context assumptions; not observed eligibility'
                )
            summaries = []
            for study in payload.get('studies', []):
                x = study.get('sqlite_execution', {})
                if x.get('executed_at'):
                    summaries.append(
                        {
                            k: v
                            for k, v in {
                                'study_id': x.get('study_id'),
                                'execution_id': x.get('execution_id'),
                                'question': study.get('question'),
                                'verdict': study.get('association_verdict'),
                                'endpoint': x.get('endpoint'),
                                'arm_A_n': x.get('matched_n'),
                                'arm_B_n': x.get('comparator_n'),
                                'difference': x.get('rate_difference'),
                                'interval': x.get('rate_difference_interval'),
                                'equivalence': x.get('equivalence'),
                                'passage': x.get('evidence_passage'),
                            }.items()
                            if v is not None
                        }
                    )
            payload = bounded(payload)
            payload['state'] = facts
            if summaries:
                from .training_repairs import study_summary

                payload['executed_study_summaries'] = [
                    study_summary(s)
                    for s in payload.get('studies', [])
                    if s.get('sqlite_execution', {}).get('executed_at')
                ]
            payload.pop('studies', None)
            system += (
                ' Answer concisely, at most 80 words; one missingness statement only. '
                'Never repeat a sentence. The state contains authoritative known facts. '
                'Executed study summaries are available evidence even when inconclusive; '
                'do not say no study exists. Inconclusive does not mean ineffective.'
            )
            payload.pop('patient', None)  # original bundle stays local; state is the clinical projection
            payload['context_scope'] = 'Bounded context; omissions are unknown, not negative.'

        # Clinical observations remain available; sequence strings are not clinical measurements.
        def compact(obj):
            if isinstance(obj, list):
                return [compact(x) for x in obj]
            if not isinstance(obj, dict):
                return obj
            return {
                k: (
                    dict(sha256=hashlib.sha256(str(v).encode()).hexdigest(), length=len(str(v)))
                    if k in {'observedSeq', 'referenceSeq'}
                    else compact(v)
                )
                for k, v in obj.items()
                if k not in {'features', 'probabilities', 'probability', 'meta', 'text', 'identifier'}
                or k == 'text'
                and 'resourceType' not in obj
            }

        payload = compact(payload)
        if not payload.get('field') and len(payload.get('field_seeds', [])) == 1:
            payload['field'] = payload['field_seeds'][0].get('field')
        for key in ['patient', 'patient_fhir_bundle']:
            b = payload.get(key)
            if isinstance(b, dict) and b.get('resourceType') == 'Bundle':
                payload[key] = {
                    'timestamp': b.get('timestamp'),
                    'resources': [
                        e['resource']
                        for e in b.get('entry', [])
                        if e.get('resource', {}).get('resourceType') != 'MolecularSequence'
                    ],
                }
        # Only ancestors are necessary; unrelated completed fields inflate the prompt.
        if 'parent_results' in payload:
            path = payload.get('field', '')
            payload['parent_results'] = {
                k: v
                for k, v in payload['parent_results'].items()
                if k in ['CarePlan.description', 'CarePlan.activity[extended/Therapieempfehlung]']
            }
        payload['context_scope'] = (
            'Bounded excerpts; omitted information is unknown, never negative. No inference from an absent excerpt.'
        )
        omissions = []
        for key in ['evidence', 'sources', 'evidence_passages', 'retrieved_evidence']:
            if isinstance(payload.get(key), list):
                for e in payload[key]:
                    if isinstance(e, dict) and isinstance(e.get('text'), str) and len(e['text']) > 2400:
                        e['text'] = e['text'][:2400]
                        e['excerpt_only'] = True
                        omissions.append(key + ':excerpt')
        while self.count(system, payload) > 3000:
            # Remove whole auxiliary sections before touching clinical facts or the
            # compact numerical evidence needed to interpret a study.
            auxiliary = next(
                (
                    k
                    for k in (
                        'previous_answers',
                        'treatment_protocols',
                        'prerequisite_questions',
                        'policy_guidance',
                        'resource_references',
                        'field_action_context',
                        'previous_field',
                    )
                    if k in payload
                ),
                None,
            )
            if auxiliary:
                payload.pop(auxiliary)
                omissions.append(auxiliary)
                continue
            if (
                isinstance(payload.get('executed_study_summaries'), list)
                and len(payload['executed_study_summaries']) > 1
            ):
                payload['executed_study_summaries'].pop()
                omissions.append('executed_study_summaries:last_item')
                continue
            if text_mode and payload.get('request_stage') in {'investigation', 'field_draft'}:
                essential = {
                    'field',
                    'request_stage',
                    'action',
                    'question',
                    'options',
                    'state',
                    'executed_study_summaries',
                    'evidence',
                    'context_scope',
                }
                extras = [k for k in payload if k not in essential]
                if extras:
                    k = max(extras, key=lambda k: len(json.dumps(payload[k])))
                    payload.pop(k)
                    omissions.append(k)
                    continue
                state = payload.get('state', {})
                if isinstance(state, dict):
                    removed_fact = False
                    # Remove whole facts, never truncate a value into a different assertion.
                    for section in ('measurements', 'biomarkers'):
                        if isinstance(state.get(section), dict) and len(state[section]) > 4:
                            k = max(state[section], key=lambda k: len(json.dumps(state[section][k])))
                            state[section].pop(k)
                            omissions.append('state.' + section + '.' + k)
                            removed_fact = True
                            break
                    else:
                        optional = [
                            k
                            for k in state
                            if k
                            not in {
                                'icd10',
                                't',
                                'n',
                                'm',
                                'receptor_assessment',
                                'treatment_line',
                                'regimen_context',
                            }
                        ]
                        if optional:
                            k = max(optional, key=lambda k: len(json.dumps(state[k])))
                            state.pop(k)
                            omissions.append('state.' + k)
                            continue
                    if removed_fact:
                        continue
            lists = [
                k
                for k in [
                    'evidence',
                    'sources',
                    'evidence_passages',
                    'retrieved_evidence',
                    'graph_context',
                    'graph_nodes',
                    'studies',
                ]
                if isinstance(payload.get(k), list)
                and len(payload[k])
                > (
                    1
                    if text_mode
                    and payload.get('request_stage') in {'field_draft', 'investigation'}
                    and k == 'evidence'
                    else 0
                )
            ]
            if lists:
                k = max(lists, key=lambda k: len(json.dumps(payload[k])))
                payload[k].pop()
                omissions.append(k + ':last_item')
                continue
            keys = [
                k
                for k in [
                    'patient_fhir_bundle',
                    'patient',
                    'graph_context',
                    'field_completion_status',
                    'patient_state',
                    'parent_results',
                    'state',
                    'policy_guidance',
                    'current_careplan_field_state',
                    'current_field_state',
                    'rag_agent_seed_questions',
                    'patient_summary',
                ]
                if k in payload
            ]
            if text_mode and payload.get('request_stage') in {'field_draft', 'investigation'}:
                keys = [k for k in keys if k not in {'state', 'patient_summary'}]
                keys += [
                    k
                    for k in [
                        'field_action_context',
                        'previous_field',
                        'studies',
                        'policy_guidance',
                        'parent_results',
                    ]
                    if k in payload and k not in keys
                ]
            if not keys:
                self.progress(request_status='unresolved', retry_reason='prompt_budget_exceeded')
                with self.audit.open('a', encoding='utf-8') as f:
                    f.write(
                        json.dumps(
                            {
                                'event': 'prompt_budget_exceeded',
                                'field': payload.get('field'),
                                'stage': payload.get('request_stage'),
                                'tokens': self.count(system, payload),
                                'omissions': omissions,
                            }
                        )
                        + '\n'
                    )
                if text_mode:
                    return 'UNRESOLVED: Provider context budget cannot contain the essential question.'
                return {'designs': [], 'fields': [], 'generation_error': 'prompt_budget_exceeded'}
            k = max(keys, key=lambda k: len(json.dumps(payload[k])))
            payload.pop(k)
            omissions.append(k)
        with self.audit.open('a', encoding='utf-8') as f:
            f.write(
                json.dumps(
                    {
                        'tokens': self.count(system, payload),
                        'omissions': omissions,
                        'field': payload.get('field'),
                    }
                )
                + '\n'
            )
        # Request-local budgets: never mutate a shared provider while cases overlap.
        client = copy.copy(self.llm)
        stage = payload.get('request_stage', '')
        output_limit = (
            (
                768
                if stage == 'medication_dose'
                else 128
                if stage in {'investigation', 'hypothesis', 'study_design'}
                else 256
            )
            if text_mode
            else 1024
        )
        if hasattr(client, 'max_tokens'):
            client.max_tokens = min(client.max_tokens, output_limit)
        if hasattr(client, 'transport_attempts') or hasattr(client, '_request'):
            client.transport_attempts = 1
        # A limited pack must not be described to the model as complete.
        system = system.replace(
            'complete de-identified clinical FHIR Bundle', 'bounded de-identified clinical context'
        )
        self.progress(retry_reason=None, provider_status=None)
        for attempt in range(3):
            self.progress(
                request_field=payload.get('field'),
                request_attempt=attempt + 1,
                request_status="requesting",
                retry_reason=None,
                request_stage=payload.get("request_stage", "text" if text_mode else "structured_study"),
                hypothesis_component=payload.get("hypothesis_component"),
            )
            started = time.monotonic()
            try:
                response = (client.complete_text if text_mode else client.complete_json)(
                    system, '### TASK\n' + json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
                )
                self.progress(request_status='completed', retry_reason=None)
                with self.audit.open('a', encoding='utf8') as f:
                    f.write(
                        json.dumps(
                            {
                                'event': 'completed',
                                'field': payload.get('field'),
                                'attempt': attempt + 1,
                                'elapsed_seconds': round(time.monotonic() - started, 3),
                                'output_limit': getattr(client, 'max_tokens', None),
                                'response_characters': len(str(response)),
                            }
                        )
                        + '\n'
                    )
                return response
            except ProviderError as e:
                reason = e.code or ('http_' + str(e.status) if e.status else type(e).__name__)
                terminal = text_mode and e.code in {'truncated_completion', 'refusal'}
                self.progress(
                    request_status='unresolved' if terminal else 'retrying' if attempt < 2 else 'failed',
                    retry_reason=reason,
                    provider_status=e.status,
                )
                with self.audit.open('a', encoding='utf-8') as f:
                    f.write(
                        json.dumps(
                            {
                                'event': 'provider_error',
                                'field': payload.get('field'),
                                'attempt': attempt + 1,
                                'code': e.code,
                                'status': e.status,
                                'reason': reason,
                                'elapsed_seconds': round(time.monotonic() - started, 3),
                                'output_limit': getattr(client, 'max_tokens', None),
                            }
                        )
                        + '\n'
                    )
                if text_mode and e.code in {'truncated_completion', 'empty_completion', 'refusal'}:
                    if e.code in {'truncated_completion', 'refusal'} or attempt >= 1:
                        return 'UNRESOLVED: Provider could not produce a complete answer (' + e.code + ').'
                    system += ' Answer in at most 80 words; preserve essential qualifications.'
                elif not text_mode and e.code in {
                    'invalid_completion',
                    'invalid_json_completion',
                    'truncated_completion',
                    'refusal',
                }:
                    if attempt == 2:
                        # Explicit generation failure, no invented answer or training target.
                        return {'fields': [], 'citations': [], 'generation_error': e.code}
                    system += ' Return compact JSON only; do not repeat the input.'
                elif e.status in {429, 500, 502, 503, 504} or e.code in {
                    'read_timeout',
                    'connection_reset',
                    'connection_error',
                }:
                    if attempt == 2:
                        raise
                    time.sleep(5 * (attempt + 1))
                else:
                    raise
