def build_tumor_board_decision(reviews):
    if not isinstance(reviews, list):
        raise ValueError('reviews must be a list')
    if len(reviews) == 0:
        raise ValueError('reviews must be nonempty')
    required_roles = ['surgery', 'radiation_oncology', 'medical_oncology']
    allowed_recs = ['OP', 'ST', 'CH', 'hold', 'supportive']
    roles_present = []
    seen = {}
    for review in reviews:
        if not isinstance(review, dict):
            raise ValueError('each review must be a dict')
        if 'role' not in review:
            raise ValueError('review missing role')
        role = review['role']
        if not isinstance(role, str):
            raise ValueError('role must be a string')
        if role not in required_roles:
            raise ValueError('unexpected role: ' + role)
        if role in seen:
            raise ValueError('duplicate role: ' + role)
        seen[role] = True
        if 'recommendation' not in review:
            raise ValueError('review missing recommendation')
        rec = review['recommendation']
        if not isinstance(rec, str):
            raise ValueError('recommendation must be a string')
        if rec not in allowed_recs:
            raise ValueError('invalid recommendation: ' + rec)
        if 'rationale' not in review:
            raise ValueError('review missing rationale')
        rationale = review['rationale']
        if not isinstance(rationale, str):
            raise ValueError('rationale must be a string')
        roles_present.append(role)
    for role in required_roles:
        if role not in seen:
            raise ValueError('missing required role: ' + role)
    recs = []
    for review in reviews:
        recs.append(review['recommendation'])
    all_same = True
    first = recs[0]
    for rec in recs:
        if rec != first:
            all_same = False
    if all_same:
        status = 'consensus_proposal'
        disagreements = []
    else:
        status = 'disagreement_requires_reconciliation'
        disagreements = []
        for review in reviews:
            copy_review = {}
            for key in review:
                copy_review[key] = review[key]
            disagreements.append(copy_review)
    modalities = []
    canonical = ['OP', 'ST', 'CH']
    for modality in canonical:
        found = False
        for rec in recs:
            if rec == modality:
                found = True
        if found:
            modalities.append(modality)
    coordination = {
        'modalities': modalities,
        'sequencing_unresolved': True,
        'reconciliation_required': not all_same,
    }
    result = {
        'roles_present': roles_present,
        'status': status,
        'disagreements': disagreements,
        'coordination': coordination,
        'decision_final': False,
        'clinical_recommendation': False,
    }
    return result
