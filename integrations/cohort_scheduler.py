def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_tasks(tasks, max_attempts):
    if not isinstance(tasks, list):
        raise ValueError('tasks must be a list')
    if not _is_int(max_attempts) or max_attempts <= 0:
        raise ValueError('max_attempts must be a positive integer')
    seen = []
    for task in tasks:
        if not isinstance(task, dict):
            raise ValueError('each task must be a dict')
        tid = task.get('id')
        if not isinstance(tid, str) or tid == '':
            raise ValueError('task id must be a nonempty string')
        if tid in seen:
            raise ValueError('task ids must be unique')
        seen.append(tid)
        deps = task.get('depends_on', [])
        if not isinstance(deps, list):
            raise ValueError('depends_on must be a list')
        for dep in deps:
            if not isinstance(dep, str) or dep == '':
                raise ValueError('dependency ids must be nonempty strings')
        attempts = task.get('attempts', 0)
        if not _is_int(attempts) or attempts < 0:
            raise ValueError('attempts must be a nonnegative integer')


def _status_of(task):
    status = task.get('status', 'pending_supervisor')
    if not isinstance(status, str):
        return 'pending_supervisor'
    return status


def _role_of(task):
    role = task.get('role')
    if not isinstance(role, str):
        return None
    return role


def _allowed_role(role):
    return role == 'variant_mapping' or role == 'training_data' or role == 'research'


def _deps_of(task):
    deps = task.get('depends_on', [])
    if not isinstance(deps, list):
        return []
    return deps


def _attempts_of(task):
    attempts = task.get('attempts', 0)
    if not _is_int(attempts):
        return 0
    return attempts


def select_next(tasks, max_attempts=2):
    _validate_tasks(tasks, max_attempts)
    status_by_id = {}
    for task in tasks:
        status_by_id[task.get('id')] = _status_of(task)
    running_ids = []
    for task in tasks:
        if _allowed_role(_role_of(task)) and _status_of(task) == 'running':
            running_ids.append(task.get('id'))
    blocked = {}
    exhausted = []
    selected = None
    for task in tasks:
        role = _role_of(task)
        if not _allowed_role(role):
            continue
        status = _status_of(task)
        if status != 'pending' and status != 'queued' and status != 'failed':
            continue
        attempts = _attempts_of(task)
        if attempts >= max_attempts:
            exhausted.append(task.get('id'))
            continue
        incomplete = []
        for dep in _deps_of(task):
            dep_status = status_by_id.get(dep)
            if dep_status != 'completed':
                if dep not in incomplete:
                    incomplete.append(dep)
        if len(incomplete) > 0:
            blocked[task.get('id')] = incomplete
            continue
        if selected is None and len(running_ids) == 0:
            selected = task.get('id')
    if selected is not None:
        action = 'execute'
    else:
        action = 'wait'
    return {
        'selected': selected,
        'running': running_ids,
        'blocked': blocked,
        'exhausted': exhausted,
        'action': action,
    }


def apply_result(task, result):
    if not isinstance(task, dict):
        raise ValueError('task must be a dict')
    if not isinstance(result, dict):
        raise ValueError('result must be a dict')
    role = _role_of(task)
    if not _allowed_role(role):
        raise ValueError('task role not allowed')
    if _status_of(task) != 'running':
        raise ValueError('task must be running')
    tid = task.get('id')
    if not isinstance(tid, str) or tid == '':
        raise ValueError('task id must be a nonempty string')
    if result.get('task_id') != tid:
        raise ValueError('result task_id must match task id')
    outcome = result.get('status')
    if outcome != 'completed' and outcome != 'failed':
        raise ValueError('result status must be completed or failed')
    if outcome == 'completed':
        if not result.get('evidence'):
            raise ValueError('completed result requires evidence')
    new_task = {}
    for key in task.keys():
        new_task[key] = task.get(key)
    new_task['status'] = outcome
    new_task['result'] = result.copy()
    return new_task
