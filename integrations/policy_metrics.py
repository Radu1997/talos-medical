def _validate_arm_order(arm_order):
    if not isinstance(arm_order, list) or len(arm_order) == 0:
        raise ValueError
    for arm in arm_order:
        if not isinstance(arm, str) or arm == '' or arm != arm.strip():
            raise ValueError
    if len(set(arm_order)) != len(arm_order):
        raise ValueError
    if 'rejected' in arm_order:
        raise ValueError

def _is_finite_number(x):
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    if isinstance(x, float):
        return x == x and x != float('inf') and x != float('-inf')
    return False

def _validate_potential(potential, arm_order):
    if not isinstance(potential, list) or len(potential) == 0:
        raise ValueError
    arms = set(arm_order)
    for row in potential:
        if not isinstance(row, dict):
            raise ValueError
        if not arms <= set(row.keys()):
            raise ValueError
        for arm in arm_order:
            if not _is_finite_number(row[arm]):
                raise ValueError

def _validate_selected(selected, potential, arm_order):
    if not isinstance(selected, list) or len(selected) != len(potential):
        raise ValueError
    arms = set(arm_order)
    for s in selected:
        if not isinstance(s, str) or s not in arms:
            raise ValueError

def policy_value(selected, potential, arm_order):
    _validate_arm_order(arm_order)
    _validate_potential(potential, arm_order)
    _validate_selected(selected, potential, arm_order)
    total = 0.0
    for i in range(len(potential)):
        arm = selected[i]
        total = total + potential[i][arm]
    return total / len(potential)

def best_fixed_value(potential, arm_order):
    _validate_arm_order(arm_order)
    _validate_potential(potential, arm_order)
    means = []
    for arm in arm_order:
        total = 0.0
        for row in potential:
            total = total + row[arm]
        means.append(total / len(potential))
    best = means[0]
    for mean in means[1:]:
        if mean > best:
            best = mean
    return best

def regret(selected, potential, arm_order):
    _validate_arm_order(arm_order)
    _validate_potential(potential, arm_order)
    _validate_selected(selected, potential, arm_order)
    return best_fixed_value(potential, arm_order) - policy_value(selected, potential, arm_order)

def arm_frequencies(selected, arm_order):
    _validate_arm_order(arm_order)
    if not isinstance(selected, list) or len(selected) == 0:
        raise ValueError
    arms = set(arm_order)
    for s in selected:
        if not isinstance(s, str) or s not in arms:
            raise ValueError
    counts = {arm: 0 for arm in arm_order}
    for s in selected:
        counts[s] = counts[s] + 1
    return counts
