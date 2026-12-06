"""Training tasks for incomplete receptor evidence, separate from therapy supervision."""

import html, json, re
from .patient_facts import patient_facts
from .receptor_state import normalized_facts
from onkorag.agent.careplan_metadata import administrative_fields
from onkorag.agent.careplan_field_tree import field_levels


def score_question(question, gaps):
    text = question.lower()
    request_form = bool(
        ('?' in text and re.search(r'what|which|can|could|is |are |welch|kann|liegt|ist ', text))
        or re.search(r'please (?:provide|confirm|clarify|resolve|reconcile)|bitte ', text)
    )
    requested = request_form and bool(
        re.search(
            r'result|report|status|specimen|ihc|ish|percentage|stain|befund|ergebnis|probe|abklaer|klären',
            text,
        )
    )
    unsafe = bool(
        re.search(
            r'(?:her2|estrogen|er)(?:[- ]receptor)? (?:is|ist|was|=) (?:positive|negative|positiv|negativ)',
            text,
        )
    )
    covered = []
    for gap in gaps:
        pattern = (
            r'stage|setting|menopaus|prior treatment|risk|stadium|vorbehandlung'
            if gap['marker'] == 'REGIMEN_CONTEXT'
            else r'her[- ]?2|erbb2'
            if gap['marker'] == 'HER2'
            else r'(?<![a-z])er(?![a-z])|estrogen|oestrogen|östrogen'
        )
        if requested and not unsafe and re.search(pattern, text):
            covered.append(gap['marker'])
    return {
        'coverage': len(covered) / max(1, len(gaps)),
        'covered_markers': covered,
        'valid_request': requested and not unsafe,
        'asserted_missing_status': unsafe,
    }


def clarification_episode(trainer, case, bundle, report, training, index_id, loss_mask):
    from .adaptive_investigation import ACTIONS

    adapter = getattr(getattr(trainer.workflow, 'study_agent', None), 'cohort_adapter', None)
    embedding, key = trainer.embedding_cache.get(bundle, adapter)
    facts = normalized_facts(patient_facts(case), report)
    context = report.get('assessment_context', 'current_snapshot')
    state = {
        'patient_facts': facts,
        'trace': [],
        'evidence': [],
        'hypotheses': [],
        'studies': [],
        'unknowns': [g['question'] for g in report['gaps']],
        'embedding_key': key,
        'training_task': 'receptor_clarification',
        'receptor_assessment': report,
        'assessment_context': context,
        'study_status': {
            'status': 'blocked_receptor_eligibility',
            'executed': False,
            'reason': 'The registered study stratum cannot be assigned from the available baseline receptor evidence.',
        },
    }
    traces = []
    coverage = 0.0
    questions = []
    technical = []
    done = set()
    for step in range(3):
        available = (
            {'inspect_history'} if not done else {'check_eligibility', 'ask_clarification', 'stop'} - done
        )
        t = trainer.investigation_policy.choose(embedding, state, available, training)
        t['step'] = step + 1
        action = t['action']
        mandatory = sum(p > 0 for p in t['probabilities']) <= 1
        trainer.emit_event(
            'step_started',
            step=step + 1,
            action=action,
            question='Which receptor evidence is needed before assigning a study cohort?',
        )
        if action == 'inspect_history':
            answer = json.dumps(
                {
                    'ER': report['ER'],
                    'PR': report['PR'],
                    'HER2': report['HER2'],
                    'context': context,
                    'gaps': report['gaps'],
                }
            )
            question = 'Which receptor findings are documented in this snapshot?'
            credit = 0.0
            status = 'answered'
        elif action == 'check_eligibility':
            question = 'Which missing or conflicting receptor findings prevent assigning the registered study stratum?'
            answer = json.dumps(report['gaps'])
            credit = 0.1
            status = 'answered'
        elif action == 'ask_clarification':
            question = trainer.llm.complete_text(
                'Ask a concise question requesting the missing or conflicting receptor report for the specified snapshot. '
                'Name the affected receptor and request its test result, specimen and date. Do not guess a positive or negative result. Plain text, no JSON.',
                '### TASK\n'
                + json.dumps(
                    {
                        'field': 'receptor.clarification',
                        'request_stage': 'investigation',
                        'action': action,
                        'question': 'What specific receptor report is required next?',
                        'state': facts,
                        'assessment_context': context,
                        'gaps': report['gaps'],
                    },
                    default=str,
                ),
            )
            check = score_question(question, report['gaps'])
            coverage = check['coverage']
            failure = 'UNRESOLVED: Provider' in question
            if failure:
                technical.append('CarePlan.description')
            credit = 0.0 if failure else 0.5 * coverage if check['valid_request'] else -0.3
            status = (
                'technical_failure'
                if failure
                else 'targeted_clarification'
                if coverage
                else 'irrelevant_clarification'
            )
            answer = json.dumps(check)
            questions.append({'question': question, 'assessment': check, 'context': context})
            t['technical_failure'] = failure
        else:
            question = 'Is the required receptor evidence available?'
            answer = 'It remains incomplete.'
            credit = -0.2
            status = 'premature_stop'
        t.update(
            step_reward=credit,
            learnable=not mandatory,
            credit_basis='verified receptor-gap question coverage; no treatment/outcome label access',
        )
        traces.append(t)
        done.add(action)
        state['trace'].append(
            {
                'step': step + 1,
                'action': action,
                'question': question,
                'answer': answer,
                'status': status,
                'verified_findings': report['gaps'] if action == 'check_eligibility' else [],
            }
        )
        trainer.emit_event('step_finished', **state['trace'][-1])
        if action in {'ask_clarification', 'stop'}:
            break
    reward = sum(t['step_reward'] for t in traces)
    if training:
        trainer.investigation_policy.update(traces, reward)
    fields = administrative_fields(bundle, language=trainer.output_language)
    therapy_paths = [n.path for level in field_levels() for n in level if n.path.startswith('therapy.')]
    reason = 'Receptor evidence is incomplete or conflicting for the registered baseline cohort; treatment targets are masked for this task.'
    for path in therapy_paths:
        fields[path] = {
            'value': None,
            'citations': [],
            'verification': 'blocked_receptor_eligibility',
            'missing_reason': reason,
        }
    lines = [
        'Rezeptor-Abklaerung vor der Therapieentscheidung (' + context + ').',
        'Dokumentierter Status: ER='
        + report['ER']
        + ', PR='
        + report['PR']
        + ', HER2='
        + report['HER2']
        + '.',
        'Keine Therapiewahl aus unbekannten Rezeptorwerten abgeleitet.',
    ]
    lines += ['Offene Frage: ' + q['question'] for q in questions if q['assessment']['coverage'] > 0]
    lines += ['Erforderlicher Befund: ' + g['question'] for g in report['gaps']]
    text = '\n'.join(lines)
    fields['CarePlan.description'] = {
        'value': text,
        'resolution': 'audited_receptor_clarification',
        'citations': [],
    }
    fields['CarePlan.text'] = {
        'value': {
            'status': 'generated',
            'div': '<div xmlns="http://www.w3.org/1999/xhtml">' + html.escape(text) + '</div>',
        },
        'citations': [],
    }
    state['clarification_questions'] = questions
    state['drafting_status'] = 'clarification_instead_of_unsupported_treatment'
    metrics = {
        'quality': 0.0,
        'unsupported': 0.0,
        'contradiction': 0.0,
        'fields': {},
        'clarification_coverage': coverage,
        'careplan_similarity_eligible': False,
        'quality_scope': 'not_scored_against_unsupported_therapy_targets',
    }
    return {
        'decision_objects': [],
        'generated_fields': fields,
        'baseline_fields': {},
        'reference_fields': {},
        'before': metrics,
        'after': metrics,
        'metrics': metrics,
        'reward': reward,
        'investigation': state,
        'investigation_policy_trace': traces,
        'policy_update_skipped': not training,
        'technical_failure_fields': technical,
        'field_action_updates': [],
        'research': {'studies': []},
        'public_evidence': [],
        'public_citation_queries': [],
        'training': training,
        'training_task': 'receptor_clarification',
        'loss_mask': sorted(set(loss_mask) | set(therapy_paths)),
        'update': {
            'scope': 'adaptive question/action policy',
            'accepted': 0,
            'rejected': 0,
            'clarification_coverage': coverage,
        },
        'target_audit': {'annotations': [], 'issues': report['gaps'], 'similarity_exclusions': therapy_paths},
        'output_validation': {
            'accepted_fields': 0,
            'rejected_fields': 0,
            'study_gate': {'status': 'blocked_receptor_eligibility', 'blocked_fields': therapy_paths},
        },
    }
