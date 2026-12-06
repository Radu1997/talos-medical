def simulate_clonal_evolution(primary, escape, rescue):
    ids = [primary, escape, rescue]
    for cid in ids:
        if not isinstance(cid, str) or cid.strip() == '':
            raise ValueError('clone ids must be nonempty strings')
    if len(set(ids)) != 3:
        raise ValueError('clone ids must be distinct')

    fractions = [
        (0.75, 0.20, 0.05),
        (0.78, 0.18, 0.04),
        (0.80, 0.15, 0.05),
        (0.80, 0.15, 0.05),
        (0.60, 0.35, 0.05),
        (0.40, 0.55, 0.05),
        (0.25, 0.65, 0.10),
        (0.20, 0.65, 0.15),
        (0.15, 0.40, 0.45),
        (0.10, 0.25, 0.65),
    ]
    statuses = [
        'stable', 'progressing', 'progressing', 'stable', 'regressing',
        'regressing', 'progressing', 'progressing', 'regressing', 'stable',
    ]
    burdens = [0.55, 0.62, 0.70, 0.70, 0.60, 0.52, 0.60, 0.68, 0.55, 0.48]
    careplan_indices = [None, None, None, 3, None, None, None, 7, None, None]

    rows = []
    for i in range(10):
        frac = fractions[i]
        total = frac[0] + frac[1] + frac[2]
        norm = (frac[0] / total, frac[1] / total, frac[2] / total)
        clone_fractions = {}
        clone_fractions[primary] = norm[0]
        clone_fractions[escape] = norm[1]
        clone_fractions[rescue] = norm[2]
        dominant = primary
        best = norm[0]
        if norm[1] > best:
            best = norm[1]
            dominant = escape
        if norm[2] > best:
            best = norm[2]
            dominant = rescue
        row = {
            'index': i,
            'clone_fractions': clone_fractions,
            'dominant_clone': dominant,
            'careplan_index': careplan_indices[i],
            'progression_status': statuses[i],
            'tumor_burden_fraction': burdens[i],
            'observed': False,
            'numeric_effect_basis': 'explicit_toy_assumption',
            'causal_clinical_claim': False,
        }
        rows.append(row)
    return rows
