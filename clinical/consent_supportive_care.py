from copy import deepcopy


def build_consent_support_plan(consent, goals, needs):
    if not isinstance(consent, dict):
        raise ValueError('consent must be a dict')
    if not isinstance(goals, list):
        raise ValueError('goals must be a list')
    if not isinstance(needs, dict):
        raise ValueError('needs must be a dict')

    consent_keys = [
        'capacity',
        'informed',
        'voluntary',
        'alternatives_discussed',
        'questions_answered',
        'decision',
    ]
    for key in consent_keys:
        if key not in consent:
            raise ValueError('consent missing key: ' + key)
    for key in consent_keys:
        if key == 'decision':
            continue
        if not isinstance(consent[key], bool):
            raise ValueError('consent element must be boolean: ' + key)
    decision = consent['decision']
    if decision != 'consented' and decision != 'declined':
        raise ValueError('consent decision must be consented or declined')

    if len(goals) == 0:
        raise ValueError('goals must be nonempty')
    seen = []
    for goal in goals:
        if not isinstance(goal, str):
            raise ValueError('goal must be a string')
        if goal == '':
            raise ValueError('goal must be nonempty')
        if goal in seen:
            raise ValueError('goals must be unique')
        seen.append(goal)

    need_keys = ['supportive', 'palliative', 'emergency', 'end_of_life']
    if len(needs) != len(need_keys):
        raise ValueError('needs must have exactly four domains')
    for key in need_keys:
        if key not in needs:
            raise ValueError('needs missing domain: ' + key)
        if not isinstance(needs[key], list):
            raise ValueError('need domain must be a list: ' + key)
        for item in needs[key]:
            if not isinstance(item, str):
                raise ValueError('need item must be a string')

    unresolved = []
    for key in [
        'capacity',
        'informed',
        'voluntary',
        'alternatives_discussed',
        'questions_answered',
    ]:
        if consent[key] is False:
            unresolved.append(key)

    if len(unresolved) == 0:
        status = 'complete'
    else:
        status = 'incomplete'

    care_plan = {
        'status': 'draft',
        'intent': 'proposal',
        'domains': deepcopy(needs),
    }

    return {
        'consent_decision': decision,
        'shared_decision_status': status,
        'goals_of_care': list(goals),
        'care_plan': care_plan,
        'unresolved': unresolved,
        'administered': False,
        'clinical_recommendation': False,
    }
