"""Compile study choices into an executable, prespecified descriptive contract."""

import json

EXPOSURES = {'biomarker_match', 'treatment_exposed'}
OUTCOMES = {'field_populated', 'response_observed', 'toxicity_observed'}


def validate_design(design):
    d = dict(design)
    errors = list(d.get("design_errors", []))
    if d.get('exposure') not in EXPOSURES:
        errors.append('Unsupported exposure variable')
    if d.get('outcome') not in OUTCOMES:
        errors.append('Unsupported endpoint variable')
    if d.get('analysis') != 'descriptive_binary':
        errors.append('Unsupported analysis')
    if d.get('outcome') != 'field_populated' and (
        type(d.get('followup_days')) is not int or d['followup_days'] <= 0
    ):
        errors.append('Missing fixed positive observation horizon')
    if errors:
        return {
            'hypothesis_id': d.get('hypothesis_id'),
            'design_errors': errors,
            'exposure': None,
            'outcome': None,
            'analysis': None,
        }
    return d


def plain_designs(llm, hypotheses, cohort, patient_state):
    designs = []
    horizons = {
        r.get('study_observations', {}).get('followup_days')
        for r in cohort
        if r.get('study_observations', {}).get('response_observed') is not None
    }
    horizons = {h for h in horizons if type(h) is int and h > 0}
    horizon = next(iter(horizons)) if len(horizons) == 1 else 90
    measured = {
        k: sum(r.get('study_observations', {}).get(k) is not None for r in cohort)
        for k in ('treatment_exposed', 'response_observed', 'toxicity_observed')
    }
    for h in hypotheses:
        registered = h.get('registered_design', {})
        if registered.get('contract') == 'availability-registered-v1' and registered.get(
            'hypothesis_id'
        ) == h.get('id'):
            designs.append(validate_design(registered))
            continue
        wording = (str(h.get('question', '')) + ' ' + str(h.get('outcome', ''))).lower()
        documentation = any(
            x in wording
            for x in ('field_populated', 'field population', 'field completion', 'documentation completeness')
        )
        endpoints = [k for k in ('response_observed', 'toxicity_observed') if measured[k] > 0]
        if documentation:
            endpoints.append('field_populated')
        if not endpoints:
            designs.append(
                {
                    'hypothesis_id': h['id'],
                    'design_errors': [
                        'No measured response/toxicity endpoints. Original clinical question retained; documentation is not a substitute.'
                    ],
                }
            )
            continue
        answers = {}
        for component, options in [
            (
                'exposure',
                ['biomarker_match'] + (['treatment_exposed'] if measured['treatment_exposed'] else []),
            ),
            ('outcome', endpoints),
            ('direction', ['higher', 'lower']),
        ]:
            answer = llm.complete_text(
                'Which exact option represents the original hypothesis? Return only one supplied option, or UNRESOLVED if none. Do not change the clinical question to fit the data. No JSON.',
                '### TASK\n'
                + json.dumps(
                    {
                        'field': h.get('field'),
                        'request_stage': 'study_design',
                        'design_component': component,
                        'question': h.get('question'),
                        'hypothesis': h,
                        'state': patient_state,
                        'options': options,
                        'measurement_counts': measured,
                    }
                ),
            ).strip()
            if answer not in options:
                break
            answers[component] = answer
        if len(answers) != 3:
            designs.append(
                {
                    'hypothesis_id': h['id'],
                    'design_errors': [
                        'Hypothesis could not be mapped to measured variables and a direction.'
                    ],
                }
            )
            continue
        designs.append(
            validate_design(
                {
                    'hypothesis_id': h['id'],
                    **answers,
                    'analysis': 'descriptive_binary',
                    'followup_days': horizon,
                    'horizon_policy': 'Fixed common recorded follow-up horizon, selected before examining outcome values.',
                }
            )
        )
    return {'designs': designs}


def association_verdict(result, direction):
    interval = result.get('rate_difference_interval')
    if not interval or direction not in {'higher', 'lower'}:
        return 'inconclusive'
    low, high = interval
    if direction == 'higher':
        return (
            'supports_association' if low > 0 else 'contradicts_association' if high < 0 else 'inconclusive'
        )
    return 'supports_association' if high < 0 else 'contradicts_association' if low > 0 else 'inconclusive'
