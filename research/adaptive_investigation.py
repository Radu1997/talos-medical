"""Bounded adaptive decision investigations with provenance and independent policy weights."""

from copy import deepcopy
import hashlib, html, json, re
import numpy as np
from difflib import SequenceMatcher
from .patient_facts import patient_facts, missing_known_facts
from .outcome_training import OutcomePolicyTrainer, present
from onkorag.agent.careplan_metadata import administrative_fields, ADMIN_PATHS
from onkorag.fhir.mtb_careplan_contract import field_value
from onkorag.agent.careplan_field_tree import field_levels

ACTIONS = (
    'inspect_history',
    'retrieve_peers',
    'inspect_options',
    'check_eligibility',
    'seek_counterevidence',
    'check_feasibility',
    'form_hypothesis',
    'execute_study',
    'interpret_study',
    'ask_clarification',
    'stop',
)
QUESTIONS = {
    'interpret_study': 'What conclusion is justified by the executed study and its uncertainty?',
    'inspect_history': "Which documented patient facts determine the treatment decision, and which are unknown?",
    'retrieve_peers': "Which independent training patients match this disease state and treatment history?",
    'inspect_options': "Which separate treatment options occur in those records, preserving each drug, dose, schedule and source?",
    'check_eligibility': "Which eligibility facts remain unknown for the candidate options?",
    'seek_counterevidence': "Which supplied findings challenge the candidate options or their applicability?",
    'check_feasibility': "Which exposures, comparator groups and measured endpoints can the cohort actually supply?",
    'form_hypothesis': "What directional, testable association addresses this decision using the available measurements?",
    'execute_study': "What does the registered comparison establish, and what remains inconclusive?",
    'ask_clarification': "Which specific missing input blocks the next decision?",
    'stop': "What is established and why should the investigation stop?",
}


class InvestigationPolicy:
    def __init__(self, seed=20261025):
        self.weights = {}
        self.baseline = 0.0
        self.rng = np.random.default_rng(seed)

    def choose(self, embedding, state, available, training):
        vector = np.asarray(embedding, dtype=float)
        x = np.r_[
            1.0,
            vector,
            len(state['trace']) / 8,
            len(state['evidence']) / 23,
            len(state.get('unknowns', [])) / 10,
            float(bool(state['hypotheses'])),
            float(bool(state['studies'])),
        ]
        w = np.asarray(self.weights.setdefault(str(len(x)), np.zeros((len(x), len(ACTIONS))).tolist()))
        logits = np.clip(x @ w, -20, 20)
        logits[[a not in available for a in ACTIONS]] = -np.inf
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()
        index = int(self.rng.choice(len(ACTIONS), p=probs)) if training else int(probs.argmax())
        return {
            'action': ACTIONS[index],
            'features': x.tolist(),
            'probabilities': probs.tolist(),
            'training': training,
        }

    def update(self, traces, reward):
        learnable = [
            t
            for t in traces
            if t['training'] and sum(p > 0 for p in t['probabilities']) > 1 and not t.get('technical_failure')
        ]
        for t in learnable:
            x = np.array(t['features'])
            g = -np.array(t['probabilities'])
            g[ACTIONS.index(t['action'])] += 1
            w = np.array(self.weights.setdefault(str(len(x)), np.zeros((len(x), len(ACTIONS))).tolist()))
            w += (
                0.03
                * (t.get('step_reward', reward) - self.baseline)
                * np.outer(x, g)
                / max(1, len(learnable))
            )
            self.weights[str(len(x))] = w.tolist()
        credits = [t.get('step_reward', reward) for t in learnable]
        if credits:
            self.baseline = 0.9 * self.baseline + 0.1 * sum(credits) / len(credits)

    def state(self):
        return {
            'schema': 'adaptive-investigation/v1',
            'weights': self.weights,
            'baseline': self.baseline,
            'rng': self.rng.bit_generator.state,
        }

    def restore(self, s):
        if s.get('schema') != 'adaptive-investigation/v1':
            raise ValueError('Wrong investigation policy schema')
        self.weights = s['weights']
        self.baseline = s['baseline']
        self.rng.bit_generator.state = s['rng']


def normalized_question(text):
    return re.sub(r'\W+', ' ', text.lower()).strip()


def question_topic(text):
    q = normalized_question(text)
    if re.search(r'prior (?:therap|treatment)|treatment histor|treatment line', q):
        return 'treatment_history'
    return None


def valid_question(answer, previous, seed=''):
    q = normalized_question(answer)
    if question_topic(answer) and any(question_topic(x) == question_topic(answer) for x in previous):
        return False
    forbidden = list(previous) + ([normalized_question(seed)] if seed else [])
    return bool(
        10 < len(q) < 900
        and '?' in answer
        and not any(SequenceMatcher(None, q, x).ratio() > 0.88 for x in forbidden)
        and not any(
            x in q
            for x in (
                'what single testable population',
                'return only',
                'answer unresolved',
                'no json',
                'follow up question',
                'question should be asked',
            )
        )
    )


def tool_question(action, facts):
    """Explicit audited fallback, never presented as an LLM-generated hypothesis."""
    context = (
        ', '.join(str(facts[k]) for k in ('icd10', 't', 'n', 'm') if facts.get(k))
        or 'the documented disease state'
    )
    return QUESTIONS[action].rstrip('?') + ' for ' + context + '?'


def final_narrative(fields):
    # Render only accepted clinical values. No second model can introduce a new drug/dose.
    labels = {
        'therapy.recommendation': 'Behandlungsoption',
        'therapy.medication': 'Medikation',
        'therapy.dose': 'Dosierung',
        'therapy.schedule': 'Zeitplan',
        'therapy.rationale': 'BegrÃ¼ndung',
    }
    lines = []
    citations = []
    for key, label in labels.items():
        row = fields.get(key, {})
        if row.get('verification') == 'accepted_evidence' and present(row.get('value')):
            lines.append(label + ': ' + str(row['value']))
            citations.extend(row.get('citations', []))
    unresolved = [k for k in labels if not present(fields.get(k, {}).get('value'))]
    if unresolved:
        lines.append('Offene Entscheidungsfelder: ' + ', '.join(labels[k] for k in unresolved) + '.')
    if not lines:
        lines = ['Keine belegte Therapieentscheidung verfÃ¼gbar.']
    decisions = fields.get('_decision_objects', {}).get('value', [])
    if decisions:
        lines.extend(
            'Dokumentierte Option: ' + d['ingredient'] + '. Eignung: ' + str(d['eligibility']) + '.'
            for d in decisions
        )
        lines.append(
            'Erforderliche Pruefung: Therapieeignung, Kombinationsschema, individuelle Dosisanpassung und aerztliche Freigabe.'
        )
    text = 'Dokumentierte Kandidaten; patientenspezifische Eignung nicht festgestellt.\n' + '\n'.join(lines)
    fields['CarePlan.description'] = {
        'value': text,
        'citations': citations,
        'resolution': 'derived_from_validated_fields',
    }
    fields['CarePlan.text'] = {
        'value': {
            'status': 'generated',
            'div': '<div xmlns="http://www.w3.org/1999/xhtml">' + html.escape(text) + '</div>',
        },
        'citations': citations,
        'resolution': 'derived_from_validated_fields',
    }
    return fields


def target_consistency_issues(plan):
    meds = [
        r.get('medicationCodeableConcept', {}).get('text', '').casefold()
        for r in plan.get('contained', [])
        if r.get('resourceType') == 'MedicationRequest'
    ]
    issues = []

    def actions(rows):
        for row in rows:
            title = str(row.get('title', '')).casefold()
            description = str(row.get('description', '')).casefold()
            others = [m for m in meds if m and m != title and m in description]
            if title in meds and description and title not in description and others:
                issues.append(
                    {
                        'option': row.get('title'),
                        'reason': 'Rationale names another medication but not this option',
                    }
                )
            actions(row.get('action', []))

    for r in plan.get('contained', []):
        if r.get('resourceType') == 'RequestGroup':
            actions(r.get('action', []))
    return issues


class AdaptiveTrainer(OutcomePolicyTrainer):
    narrative_last = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.investigation_policy = InvestigationPolicy()

    def emit_event(self, kind, **payload):
        observer = getattr(self, 'event_observer', None)
        if callable(observer):
            observer(kind, payload)

    def investigate(self, case, bundle, index_id, training):
        adapter = getattr(self.workflow.study_agent, 'cohort_adapter', None)
        embedding, key = self.embedding_cache.get(bundle, adapter)
        facts = patient_facts(case)
        if getattr(self.workflow, 'benchmark_registry', {}).get('receptor_normalization'):
            from .receptor_state import assess, normalized_facts

            facts = normalized_facts(facts, assess(bundle))
        from .field_policy import explicit_treatment_line

        facts['treatment_line'] = explicit_treatment_line(bundle, case)
        if getattr(self.workflow, 'benchmark_registry', {}).get('version') == 'regimen-treatment-demo-v2':
            from .regimen_benchmark import context_from_bundle

            facts['regimen_context'] = context_from_bundle(bundle)
        state = {
            'patient_facts': facts,
            'decision': 'therapy.recommendation',
            'trace': [],
            'evidence': [],
            'hypotheses': [],
            'studies': [],
            'unknowns': [],
            'seen_questions': [],
            'embedding_key': key,
        }
        state['unknowns'] = [
            k for k in ['treatment_line', 'prior_therapies', 'age_at_dx'] if not facts.get(k)
        ]
        state['candidate_eligibility_gaps'] = []
        done = set()
        traces = []
        failures = {}
        for step in range(12):
            if not done:
                available = {'inspect_history'}
            elif 'retrieve_peers' not in done:
                available = {'retrieve_peers'}
            elif 'check_feasibility' not in done:
                available = {'check_feasibility'}
            else:
                available = {
                    'inspect_options',
                    'check_eligibility',
                    'seek_counterevidence',
                    'check_feasibility',
                    'ask_clarification',
                    'stop',
                } - done
                if state['studies'] and 'interpret_study' not in done:
                    available.add('interpret_study')
                if state.get('feasible') and not state['studies'] and 'form_hypothesis' not in done:
                    available.add('form_hypothesis')
                if state['hypotheses'] and not state['studies'] and 'execute_study' not in done:
                    available.add('execute_study')
                if 'inspect_options' not in done:
                    available -= {'stop', 'ask_clarification', 'form_hypothesis'}
            # Accepted feasible work cannot be silently skipped by a stop/paraphrase action.
            if state['studies'] and 'interpret_study' not in done:
                available = {'interpret_study'}
            elif state['hypotheses'] and not state['studies'] and 'execute_study' not in done:
                available = {'execute_study'}
            elif state.get('feasible') and not state['studies'] and 'form_hypothesis' not in done:
                available = {'form_hypothesis'}
            if not available:
                break
            choice = self.investigation_policy.choose(embedding, state, available, training)
            choice['step'] = step + 1
            traces.append(choice)
            action = choice['action']
            self.emit_event('step_started', step=step + 1, action=action, question=QUESTIONS[action])
            payload = {
                'field': state['decision'],
                'request_stage': 'investigation',
                'question': QUESTIONS[action],
                'action': action,
                'state': facts,
                'studies': state['studies'],
                'previous_answers': [
                    {k: t.get(k) for k in ('action', 'answer', 'status')} for t in state['trace'][-2:]
                ],
                'evidence': state['evidence'][:2],
                'unknowns': state['unknowns'],
                'candidate_eligibility_gaps': state['candidate_eligibility_gaps'],
                'study_feasibility': state.get('study_feasibility'),
                'treatment_protocols': [
                    s['treatment_protocol'] for s in state['studies'] if s.get('treatment_protocol')
                ][:2],
                'study_exposure_definition': (
                    'Exposure and endpoints come from explicit synthetic study observations. Use the treatment protocol for arm identities; where no protocol exists, baseline studies are descriptive only. Do not infer exposure from a CarePlan.'
                    if any(
                        r.get('simulation', {}).get('version')
                        in {'completed420-outcomes-v1', 'randomized-response-v1'}
                        for r in self.workflow.cohort
                    )
                    else None
                ),
            }
            question = self.llm.complete_text(
                'Write one specific follow-up question for the selected action. Use supplied facts and previous answers. Do not repeat an answered question or answer it. Return one question ending in a question mark, no JSON.',
                '### TASK\n' + json.dumps(payload, default=str),
            )
            question_origin = 'llm'
            valid = valid_question(question, state['seen_questions'], QUESTIONS[action])
            if not valid:
                state['trace'].append(
                    {
                        'step': step + 1,
                        'action': action,
                        'question': question,
                        'status': 'rejected_question',
                        'reason': 'Duplicate, prompt echo or non-question',
                    }
                )
                # Tool execution must not disappear because question paraphrasing failed.
                if action in {
                    'inspect_history',
                    'retrieve_peers',
                    'check_feasibility',
                    'execute_study',
                    'form_hypothesis',
                    'interpret_study',
                }:
                    question = (
                        tool_question(action, facts)
                        if action
                        in {'inspect_history', 'retrieve_peers', 'check_feasibility', 'execute_study'}
                        else QUESTIONS[action]
                    )
                    question_origin = 'deterministic_tool_question'
                else:
                    done.add(action)  # No paraphrase retry without new information.
                    failures[action] = failures.get(action, 0) + 1
                    if failures[action] >= 2:
                        state['stop_reason'] = 'Question generation failed twice for ' + action
                        break
                    continue
            state['seen_questions'].append(normalized_question(question))
            self.emit_event(
                'question', step=step + 1, action=action, question=question, origin=question_origin
            )
            sources = []
            answer = ''
            status = 'answered'
            verified = []
            if action == 'inspect_history':
                answer = json.dumps(facts, ensure_ascii=False)
                sources = ['input_bundle']
            elif action == 'retrieve_peers':
                state['evidence'] = self.patient_context(case, bundle, index_id, 'broad_same_tumour')
                if any(
                    r.get('simulation', {}).get('version')
                    in {'completed420-outcomes-v1', 'randomized-response-v1'}
                    for r in self.workflow.cohort
                ):
                    from .outcome_audit import execute_outcome_audits

                    state['studies'] = execute_outcome_audits(
                        self.workflow.study_agent, self.workflow.cohort, case, bundle, index_id
                    )
                    if callable(getattr(self, 'study_observer', None)):
                        self.study_observer(state['studies'])
                if getattr(self.workflow, 'benchmark_registry', None):
                    from .treatment_benchmark import execute

                    registry = self.workflow.benchmark_registry
                    donor_rows = [r for r in self.workflow.cohort if r.get('donor_id') == index_id]
                    # During test inference the assignment is used only to identify the registered stratum;
                    # held-out outcomes never enter the study cohort.
                    stratum = getattr(self.workflow, 'benchmark_stratum', None)
                    if donor_rows:
                        stratum = donor_rows[0]['benchmark_assignment']['stratum']
                    if registry.get('version') == 'regimen-treatment-demo-v2':
                        from .regimen_benchmark import group_for

                        current = group_for(
                            facts.get('regimen_context', {}), facts.get('receptor_assessment', {})
                        )
                        # A changed receptor/setting cannot borrow a baseline group's study.
                        if current != stratum:
                            stratum = 'unclassified'
                    state['studies'] = execute(
                        self.workflow.cohort,
                        registry,
                        self.workflow.study_agent.config.study_api.database_path,
                        exclude_donor=index_id,
                        stratum=stratum,
                        partition='train',
                        decision_policy=getattr(self.workflow, 'study_decision_policy', None),
                    )
                    state['hypotheses'] = [
                        {'question': s['question'], 'origin': 'frozen_benchmark_protocol'}
                        for s in state['studies']
                    ]
                    if callable(getattr(self, 'study_observer', None)):
                        self.study_observer(state['studies'])
                sources = [e['id'] for e in state['evidence']]
                answer = f'{len(sources)} independent comparison records retrieved; observed patterns are not clinical appropriateness.'
            elif action == 'check_feasibility':
                from .scientific_method import _select

                peers = _select(
                    self.workflow.cohort,
                    case,
                    max_records=self.workflow.study_agent.config.max_cohort_records
                    if hasattr(self.workflow.study_agent, 'config')
                    else 23,
                    exclude_patient_id=index_id,
                )
                counts = {
                    k: sum(r.get('study_observations', {}).get(k) is not None for r in peers)
                    for k in ['treatment_exposed', 'response_observed', 'toxicity_observed']
                }
                from .scientific_method import _study_rows

                audit_rows, _ = _study_rows(
                    peers,
                    {'field': state['decision'], 'id': 'feasibility', 'question': 'Availability audit'},
                    case,
                )
                groups = {
                    r.get('biomarker_match') for r in audit_rows if r.get('biomarker_match') is not None
                }
                counts['biomarker_match'] = sum(r.get('biomarker_match') is not None for r in audit_rows)
                from .constrained_hypotheses import feasible_designs

                state['feasible_designs'] = feasible_designs(
                    audit_rows,
                    getattr(getattr(self.workflow.study_agent, 'config', None), 'min_cell_size', 3),
                )
                state['feasible'] = bool(state['feasible_designs']) and not bool(
                    getattr(self.workflow, 'benchmark_registry', None)
                )
                answer = json.dumps(
                    {
                        'measurement_counts': counts,
                        'clinical_study_candidate': state['feasible'],
                        'requirements': 'Both arms, dates, provenance and fixed follow-up still require SQLite validation.',
                    }
                )
                state['study_feasibility'] = {
                    'status': 'candidate'
                    if state['feasible']
                    else (
                        'blocked_missing_comparator'
                        if counts['response_observed'] or counts['toxicity_observed']
                        else 'blocked_missing_outcomes'
                    ),
                    'measurement_counts': counts,
                    'executed': False,
                    'reason': 'Clinical studies need observed exposure and outcome data; treatment mentions alone do not measure response.',
                }
                if state['studies']:
                    state['study_feasibility'] = {
                        'status': 'registered_study_executed',
                        'executed': True,
                        'measurement_counts': counts,
                        'reason': 'Frozen treatment benchmark executed; conclusions and uncertainty are in study results.',
                    }
                if not state['feasible'] and not state['studies']:
                    state['unknowns'].append(
                        'No eligible comparative design: missing endpoint measurements or comparator groups. Baseline outcome studies, if present, remain descriptive.'
                    )
            elif action == 'form_hypothesis':
                from .constrained_hypotheses import formulate

                state['hypotheses'], state['hypothesis_audit'] = formulate(
                    self.llm, state.get('feasible_designs', []), state['decision'], case.biomarkers
                )
                answer = json.dumps(state['hypotheses'])
                status = 'hypothesis_proposed' if state['hypotheses'] else 'invalid_hypothesis'
                self.emit_event(
                    'hypotheses',
                    hypotheses=state['hypotheses'],
                    status=status,
                    audit=state.get('hypothesis_audit'),
                )
            elif action == 'execute_study':
                result = self.workflow.study_agent.run(
                    case=case,
                    hypotheses=state['hypotheses'],
                    cohort=self.workflow.cohort,
                    exclude_patient_id=index_id,
                    patient_bundle=bundle,
                    evidence=state['evidence'],
                )
                verified = [
                    {'execution_id': s['sqlite_execution']['execution_id']}
                    for s in result['studies']
                    if s.get('sqlite_execution', {}).get('executed_at')
                ]
                if not verified:
                    status = 'invalid_study'
                state['study_execution_audit'] = {
                    'status': result.get('status'),
                    'verified_executions': verified,
                }
                if callable(getattr(self, 'study_observer', None)):
                    self.study_observer(result['studies'])
                state['studies'].extend(result['studies'])
                answer = json.dumps(
                    [
                        {
                            k: s.get(k)
                            for k in ['question', 'status', 'association_verdict', 'evidence_passage']
                        }
                        for s in state['studies']
                    ]
                )
            elif action == 'interpret_study':
                from .study_reward import expected_interpretation

                interpretations = []
                for study in state['studies']:
                    expected = expected_interpretation(study)
                    answer = self.llm.complete_text(
                        'Which conclusion follows from this executed study? Return exactly one option. '
                        'An interval crossing zero is inconclusive, not equivalence. Equivalence requires its prespecified test to pass. A separate exploratory preference is not a statistical conclusion; do not call it significant. No clinical efficacy claim.',
                        '### TASK\n'
                        + json.dumps(
                            {
                                'field': state['decision'],
                                'request_stage': 'investigation',
                                'question': question,
                                'state': facts,
                                'studies': [study],
                                'options': [
                                    'supports_association',
                                    'contradicts_association',
                                    'inconclusive',
                                    'equivalent_within_margin',
                                ],
                            }
                        ),
                    ).strip()
                    from .training_repairs import interpretation

                    interpretations.append(
                        {
                            'study_id': study.get('sqlite_execution', {}).get('study_id'),
                            'answer': answer,
                            'expected': expected,
                            **interpretation(answer, expected, study),
                        }
                    )
                state['interpretation_checks'] = interpretations
                answer = json.dumps(interpretations)
                status = (
                    'faithful_interpretation'
                    if all(x['faithful'] for x in interpretations)
                    else 'unfaithful_interpretation'
                )
            elif action in {'stop', 'ask_clarification'}:
                answer = 'Stopped with unresolved eligibility or evidence gaps: ' + '; '.join(
                    state['unknowns']
                )
                status = 'stopped'
            else:
                answer = self.llm.complete_text(
                    'Answer the specific investigation question using only the supplied patient facts and evidence. Do not assert clinical appropriateness from another patient treatment. State unknowns explicitly. Plain text, at most 100 words.',
                    '### TASK\n' + json.dumps({**payload, 'question': question}, default=str),
                )
                if normalized_question(answer) == normalized_question(question) or answer.strip().endswith(
                    '?'
                ):
                    status = 'rejected_answer_echo'
                    answer = 'No answer supplied; the model repeated a question.'
                elif missing_known_facts(answer, facts):
                    status = 'fact_conflict'
                elif action == 'check_eligibility':
                    state['candidate_eligibility_gaps'].append(
                        {
                            'text': answer,
                            'verification': 'unverified',
                            'source_ids': [e['id'] for e in state['evidence'][:2]],
                        }
                    )
                if status == 'answered' and action == 'check_eligibility':
                    from .clinical_contracts import audit_missingness

                    audit = audit_missingness(answer, facts)
                    if audit['rejected_missingness_claims']:
                        status = 'fact_conflict'
                    else:
                        verified = [
                            {'unknown_fact': x['claim']}
                            for x in audit['candidate_unknowns']
                            if x['status'] == 'unknown'
                        ]
                    state['candidate_eligibility_gaps'].append(
                        {'audit': audit, 'verification': 'fact_checked'}
                    )
                elif (
                    status == 'answered'
                    and action in {'inspect_options', 'seek_counterevidence'}
                    and hasattr(self.evaluator, 'nli')
                ):
                    from .candidate_evidence import validate_candidates

                    checked = validate_candidates(
                        {'therapy.recommendation': {'value': answer}}, state['evidence'], self.evaluator.nli
                    )['therapy.recommendation']
                    verified = checked.get('citations', [])
                    if not verified:
                        status = 'unsupported_answer'
                # Only independently checked findings receive positive action credit.

                sources = [e['id'] for e in state['evidence'][:2]]
            if status in {'fact_conflict', 'rejected_answer_echo', 'invalid_hypothesis'}:
                failures[action] = failures.get(action, 0) + 1
            else:
                done.add(action)
            state['trace'].append(
                {
                    'step': step + 1,
                    'action': action,
                    'question': question,
                    'question_origin': question_origin,
                    'answer': answer,
                    'source_ids': sources,
                    'status': status,
                    'verified_findings': verified,
                    'answer_verification': 'tool_fact'
                    if action in {'inspect_history', 'retrieve_peers', 'check_feasibility', 'execute_study'}
                    else 'candidate_unverified',
                }
            )
            self.emit_event('step_finished', **state['trace'][-1])
            if failures.get(action, 0) >= 2:
                state['stop_reason'] = 'Action failed twice: ' + action
                break
            if action in {'stop', 'ask_clarification'}:
                break
        if not state['studies']:
            state['study_status'] = state.get(
                'study_feasibility',
                {
                    'status': 'blocked_investigation_incomplete',
                    'executed': False,
                    'reason': state.get(
                        'stop_reason', 'Investigation budget exhausted before a valid study could execute.'
                    ),
                },
            )
        else:
            state['study_status'] = {
                'status': 'executed'
                if any(s.get('sqlite_execution', {}).get('executed_at') for s in state['studies'])
                else 'blocked_execution',
                'executed': any(s.get('sqlite_execution', {}).get('executed_at') for s in state['studies']),
                'count': len(state['studies']),
            }
        if not state['studies'] and state['study_status'].get('status') == 'candidate':
            state['study_status'] = {
                **state['study_status'],
                'status': 'blocked_before_execution',
                'reason': state.get('stop_reason', 'No accepted hypothesis reached SQLite execution.'),
                'hypothesis_audit': state.get('hypothesis_audit'),
            }
        self.emit_event(
            'investigation_finished', study_status=state['study_status'], stop_reason=state.get('stop_reason')
        )
        return state, traces

    def episode(
        self, *, case, bundle, reference_plan, training, index_id, loss_mask=(), previous_fields=None
    ):
        if getattr(self.workflow, 'benchmark_registry', {}).get('receptor_normalization'):
            from .receptor_state import assess

            report = assess(bundle)
            baseline = getattr(self.workflow, 'benchmark_receptor_assessment', None)
            if baseline and baseline['stratum'] == 'unclassified':
                report = {**baseline, 'assessment_context': 'registered_baseline'}
            if getattr(self.workflow, 'benchmark_registry', {}).get('version') == 'regimen-treatment-demo-v2':
                from .regimen_benchmark import context_from_bundle, group_for

                ctx = context_from_bundle(bundle)
                current_group = group_for(ctx, report)
                baseline_group = getattr(self.workflow, 'benchmark_stratum', None)
                if current_group == 'unclassified' or current_group != baseline_group:
                    report = deepcopy(report)
                    report['assessment_context'] = 'regimen eligibility at current timestamp'
                    report['stratum'] = 'unclassified'
                    report['gaps'].append(
                        {
                            'marker': 'REGIMEN_CONTEXT',
                            'status': 'unknown_or_incompatible',
                            'question': 'Which stage, treatment setting, prior treatment, menopausal status and risk assessment establish a compatible regimen for this snapshot?',
                        }
                    )
            if (
                report['stratum'] == 'unclassified'
                or getattr(self.workflow, 'benchmark_stratum', None) == 'unclassified'
            ):
                from .receptor_training import clarification_episode

                return clarification_episode(self, case, bundle, report, training, index_id, loss_mask)
        state, traces = self.investigate(case, bundle, index_id, training)
        self._field_context = None
        draft_args = (case, bundle, state['evidence'], state['studies'], {'investigation': state['trace']})
        from .exploratory_decision import can_draft

        draftable = any(can_draft(s) for s in state['studies'])
        if not draftable:
            draft = administrative_fields(bundle, language=self.output_language)
            for level in field_levels():
                for node in level:
                    if node.path.startswith('therapy.'):
                        draft[node.path] = {
                            'value': None,
                            'citations': [],
                            'verification': 'blocked_conclusive_study',
                            'missing_reason': 'No conclusive executed study; therapy drafting skipped.',
                        }
            state['drafting_status'] = 'skipped_no_conclusive_study'
        else:
            draft = (
                self.draft_fields(*draft_args, previous=previous_fields)
                if previous_fields is not None
                else self.draft_fields(*draft_args)
            )
        from .candidate_evidence import study_sources, validate_candidates, available_recorded_fields

        self._source_context = state['evidence'] + study_sources(state['studies'])
        draft, sources, queries = self.attach_public_citations(draft, case)
        if hasattr(self.evaluator, 'nli'):
            draft = validate_candidates(draft, sources, self.evaluator.nli)
        from .medication_candidates import reconcile_fields

        draft = reconcile_fields(draft)
        reference = {
            n.path: field_value(reference_plan, bundle, n.path)
            for level in field_levels()
            for n in level
            if n.path.startswith('therapy.')
        }
        # Supervision target is evaluator-only and never included in investigation prompts.
        target_issues = target_consistency_issues(reference_plan)
        similarity_exclusions = set(loss_mask) | (
            {'therapy.recommendation', 'therapy.regimen', 'therapy.rationale'} if target_issues else set()
        )
        from onkorag.training.target_contract import audit_targets

        scored, annotation_audit = audit_targets(reference, reference_plan, bundle)
        scored = {k: v for k, v in scored.items() if k not in similarity_exclusions}
        clinical = {k: v for k, v in draft.items() if k.startswith('therapy.') and k not in loss_mask}
        # Acceptance is evaluated without access to synthetic targets.
        acceptance = self.evaluator.evaluate(clinical, {}, sources, bundle=bundle)
        metrics = self.evaluator.evaluate(clinical, scored, sources, bundle=bundle)
        result = deepcopy(draft)
        technical = []
        accepted = 0
        rejected = 0
        for path, row in result.items():
            if row.get('technical_failure') or 'UNRESOLVED: Provider' in str(row.get('missing_reason', '')):
                technical.append(path)
            if path.startswith('therapy.') and present(row.get('value')):
                score = acceptance['fields'].get(path, {})
                if score.get('supported') and score.get('contradiction', 1) < 0.1:
                    row['verification'] = 'accepted_evidence'
                    accepted += 1
                else:
                    row['candidate_value'] = row.pop('value')
                    row['value'] = None
                    row['verification'] = 'rejected_unsupported'
                    row['missing_reason'] = 'No verified supporting passage or contradictory evidence.'
                    rejected += 1
        from .exploratory_decision import attach_evidence_field

        result = attach_evidence_field(result, state['studies'])
        from .conclusive_gate import gate_fields

        # Add full identity-matched labels only after the patient-corpus study selects an arm.
        from .study_treatment import preferred_arm

        preferred, _ = preferred_arm(state['studies'])
        if preferred is not None:
            name = preferred[0]
            from .clinical_contracts import norm

            pool = getattr(self, 'regimen_evidence', ())
            matched = [
                s
                for s in pool
                if s.get('source_type') == 'drug_label' and norm(s.get('drug', '')) == norm(name)
            ]
            if not matched and callable(self.retrieve):
                matched = [
                    s
                    for s in self.retrieve(name + ' dosage administration regimen', case)
                    if s.get('source_type') == 'drug_label' and norm(s.get('drug', '')) == norm(name)
                ]
            sources = list({s['id']: s for s in sources + matched}.values())
        if getattr(self.workflow, 'benchmark_registry', {}).get('version') == 'regimen-treatment-demo-v2':
            # Protocols describe eligible options; they never supply fabricated study outcomes.
            protocols = [
                s for s in getattr(self, 'regimen_evidence', ()) if s.get('source_type') == 'regimen_protocol'
            ]
            sources = list({s['id']: s for s in sources + protocols}.values())
        result, study_gate = gate_fields(
            result, state['studies'], sources=sources, facts=state.get('patient_facts', patient_facts(case))
        )
        accepted = sum(
            path.startswith('therapy.')
            and present(row.get('value'))
            and row.get('verification') == 'accepted_evidence'
            for path, row in result.items()
        )
        # Report similarity for the released output, not an ungated draft.
        metrics = self.evaluator.evaluate(
            {k: v for k, v in result.items() if k.startswith('therapy.') and k not in loss_mask},
            scored,
            sources,
            bundle=bundle,
        )
        # Discard pre-validation resource proposals, then assemble only accepted medication text.
        for path in list(result):
            if path.startswith('CarePlan.activity') or path == 'CarePlan.contained':
                result[path] = {
                    'value': None,
                    'missing_reason': 'No accepted structured recommendation yet.',
                    'citations': [],
                }
        from onkorag.agent.recommendation_assembly import assemble_recommendation
        from .clinical_contracts import candidate_selection

        medication = result.get('therapy.medication', {})
        selected = candidate_selection(
            medication.get('medication_candidates', []),
            state.get('patient_facts', patient_facts(case)),
            sources,
        )
        medication['medication_candidates'] = selected
        medication['selection_status'] = (
            'candidates_only'
            if not any(c['selection']['status'] == 'eligible_for_review' for c in selected)
            else 'eligible_options_require_review'
        )
        result = final_narrative(assemble_recommendation(reconcile_fields(result), bundle))
        rejected += sum(
            r.get('verification') == 'rejected_unsupported' and not present(r.get('value'))
            for r in draft.values()
        )
        repeat = sum(t['status'] in {'rejected_question', 'fact_conflict'} for t in state['trace'])
        feasibility_credit = (
            0.25
            if any(t['action'] == 'check_feasibility' and t['status'] == 'answered' for t in state['trace'])
            and not state.get('feasible')
            else 0
        )
        opportunities = available_recorded_fields(state['evidence']) - set(study_gate['blocked_fields'])
        avoidable = sum(not present(result.get(path, {}).get('value')) for path in opportunities)
        reward = float(
            np.clip(
                (
                    accepted
                    - 0.25 * avoidable
                    + 0.5 * metrics["quality"]
                    - rejected
                    - 0.5 * sum(r.get('generation_issue') == 'patient_fact_conflict' for r in result.values())
                    - 0.5 * repeat
                    + feasibility_credit
                    - 0.01 * len(traces)
                )
                / max(1, len(clinical)),
                -1,
                1,
            )
        )
        if getattr(self.workflow, 'benchmark_registry', {}).get('version') == 'regimen-treatment-demo-v2':
            # Random assigned exposure is not an optimal-treatment label. Do not reward
            # reproducing that assignment, statistical significance, or a preferred drug.
            from .regimen_benchmark import compatible_ids

            allowed = set(
                compatible_ids(
                    state['patient_facts'].get('regimen_context', {}),
                    state['patient_facts'].get('receptor_assessment', {}),
                )
            )
            proposed = {o['id'] for o in result.get('_regimen_options', {}).get('value', [])}
            metrics['eligible_regimen_coverage'] = len(proposed & allowed) / max(1, len(allowed))
            metrics['incompatible_regimens'] = len(proposed - allowed)
            metrics['reference_similarity_scope'] = (
                'Assigned exposure reconstruction; not optimal treatment accuracy'
            )
            metrics['regimen_count'] = len(proposed)
            from .training_repairs import normalized_reward

            reward, metrics['reward_components'] = normalized_reward(
                metrics['eligible_regimen_coverage'],
                len(proposed - allowed),
                state['trace'],
                state.get('interpretation_checks', []),
                state['studies'],
            )
        seen_findings = set()
        for t in traces:
            events = [e for e in state['trace'] if e.get('step') == t.get('step')]
            bad = any(
                e.get('status')
                in {
                    'rejected_question',
                    'rejected_answer_echo',
                    'fact_conflict',
                    'invalid_hypothesis',
                    'invalid_study',
                    'unsupported_answer',
                }
                for e in events
            )
            findings = [f for e in events for f in e.get('verified_findings', [])]
            new = []
            for finding in findings:
                identity = json.dumps(finding, sort_keys=True)
                if identity not in seen_findings:
                    new.append(finding)
                    seen_findings.add(identity)
            mandatory = sum(p > 0 for p in t['probabilities']) <= 1
            t['step_reward'] = 0.0 if mandatory else -0.3 if bad else min(0.3, 0.1 * len(new)) - 0.01
            if not mandatory and t['action'] == 'execute_study':
                from .study_reward import design_credit

                t['step_reward'] = design_credit(
                    [s for s in state['studies'] if s.get('origin') != 'prespecified_synthetic_benchmark']
                )
            if not mandatory and t['action'] == 'interpret_study':
                checks = state.get('interpretation_checks', [])
                t['step_reward'] = 0.2 if checks and all(c['faithful'] for c in checks) else -0.3
            t['credit_basis'] = (
                'verified_findings; registered_design; faithful_interpretation; no_significance_bonus; forced_actions_excluded'
            )
            t['verified_findings'] = new
            t['learnable'] = not mandatory
            t['technical_failure'] = any(
                'UNRESOLVED: Provider' in str(e.get('answer', ''))
                or 'UNRESOLVED: Provider' in str(e.get('question', ''))
                for e in events
            )
        if training:
            self.investigation_policy.update(traces, reward)
        empty = {'quality': 0.0, 'unsupported': 0.0, 'contradiction': 0.0, 'fields': {}}
        from .decision_objects import decisions_from_fields
        from .modality_alignment import modality_index

        decisions = result.get('_decision_objects', {}).get('value', decisions_from_fields(result))
        attempt_failures = list(technical)
        recovered = [
            p
            for p in technical
            if result.get(p, {}).get('verification') == 'accepted_evidence'
            and present(result[p].get('value'))
        ]
        technical = [p for p in technical if p not in recovered]
        return {
            'attempt_failure_fields': attempt_failures,
            'recovered_fields': recovered,
            'decision_objects': decisions,
            'modality_index': modality_index(bundle),
            'generated_fields': result,
            'baseline_fields': {},
            'reference_fields': reference,
            'before': empty,
            'after': metrics,
            'reward': reward,
            'metrics': metrics,
            'investigation': state,
            'investigation_policy_trace': traces,
            'policy_update_skipped': not training,
            'technical_failure_fields': technical,
            'field_action_updates': [],
            'research': {'studies': state['studies']},
            'public_evidence': sources,
            'public_citation_queries': queries,
            'training': training,
            'loss_mask': list(loss_mask),
            'update': {
                'scope': 'adaptive question/action policy',
                'accepted': accepted,
                'rejected': rejected,
                'recorded_information_opportunities': sorted(opportunities),
                'unfilled_opportunities': avoidable,
            },
            'target_audit': {
                'annotations': annotation_audit,
                'issues': target_issues,
                'similarity_exclusions': sorted(similarity_exclusions),
            },
            'output_validation': {
                'study_gate': study_gate,
                'accepted_fields': accepted,
                'rejected_fields': rejected,
                'narrative_source': 'accepted_structured_fields_only',
            },
        }
