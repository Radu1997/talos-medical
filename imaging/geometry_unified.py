'''Unified tumour geometry radius module.

Every coefficient in this module is hand-authored, not fitted to any outcome,
imaging, or survival data.
'''


def structural_strength(depth, plddt, delta_plddt=None):
    if depth != depth or abs(depth) == float('inf'):
        raise ValueError('depth must be finite')
    if plddt != plddt or abs(plddt) == float('inf'):
        raise ValueError('plddt must be finite')
    if delta_plddt is not None:
        if delta_plddt != delta_plddt or abs(delta_plddt) == float('inf'):
            raise ValueError('delta_plddt must be finite')
        return max(0.0, min(1.0, max(0.0, delta_plddt) / 20.0))
    return max(0.0, min(1.0, 2.0 * abs(depth - 0.5)))


def unified_base_radius(burden_rel, structural_term, adverse, jitter=0.0):
    adverse_num = 1 if adverse else 0
    radius = 2.5 + 6.0 * burden_rel + 0.8 * adverse_num + 1.2 * structural_term + 0.08 * jitter
    return max(2.5, min(9.0, radius))


def unified_geometry(burden_rel, structural_term, adverse, jitter, depth, plddt, delta_plddt=None):
    structural_term = structural_strength(depth, plddt, delta_plddt)
    base_radius = unified_base_radius(burden_rel, structural_term, adverse, jitter)
    adverse = int(adverse)
    delta_used = bool(delta_plddt is not None)
    return {
        'structural_term': float(structural_term),
        'base_radius': float(base_radius),
        'burden_rel': float(burden_rel),
        'adverse': adverse,
        'delta_used': delta_used,
    }


def describe(unified):
    return (
        f"r={unified['base_radius']:.2f} "
        f"burden={unified['burden_rel']:.2f} "
        f"term={unified['structural_term']:.2f} "
        f"adverse={unified['adverse']} "
        f"delta={unified['delta_used']}"
    )
