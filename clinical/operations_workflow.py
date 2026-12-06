def build_operational_workflow(requests):
    if not isinstance(requests, list):
        raise ValueError('requests must be a list')
    if len(requests) == 0:
        raise ValueError('requests must be nonempty')
    allowed_kinds = ('order', 'referral', 'infusion_scheduling', 'prior_authorization', 'handoff')
    seen_ids = []
    steps = []
    has_prior_auth = False
    for request in requests:
        if not isinstance(request, dict):
            raise ValueError('each request must be a dict')
        if 'id' not in request or 'kind' not in request or 'detail' not in request:
            raise ValueError('each request requires id, kind, detail')
        req_id = request['id']
        kind = request['kind']
        detail = request['detail']
        if not isinstance(req_id, str) or req_id.strip() == '':
            raise ValueError('id must be a nonempty string')
        if req_id in seen_ids:
            raise ValueError('ids must be unique')
        seen_ids.append(req_id)
        if not isinstance(kind, str) or kind not in allowed_kinds:
            raise ValueError('invalid kind')
        if not isinstance(detail, str) or detail.strip() == '':
            raise ValueError('detail must be a nonempty string')
        if kind == 'prior_authorization':
            has_prior_auth = True
        step = {
            'id': req_id,
            'kind': kind,
            'detail': detail,
            'status': 'draft',
            'completed': False,
        }
        steps.append(step)
    authorization_status = 'pending' if has_prior_auth else 'not_requested'
    return {
        'status': 'workflow_prepared',
        'steps': steps,
        'authorization_status': authorization_status,
        'scheduled': False,
        'handoff_completed': False,
        'clinical_recommendation': False,
    }
