"""Compare site-level fold confidence and summarize changes across structural predictions."""
import numpy as np


def _as_float(value, name):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(name + ' must be numeric')


def _finite_float(value, name):
    numeric = _as_float(value, name)
    if not np.isfinite(numeric):
        raise ValueError(name + ' must be finite')
    return numeric


def site_confidence(values):
    total = 0.0
    count = 0
    for value in values:
        numeric = _finite_float(value, 'site_confidence value')
        total += numeric
        count += 1
    if count == 0:
        return 0.0
    return float(total / count)


def delta_plddt(reference, mutant):
    reference_value = _finite_float(reference, 'reference')
    mutant_value = _finite_float(mutant, 'mutant')
    return float(reference_value - mutant_value)


def stabilisation_loss(delta, scale=20.0):
    delta_value = _as_float(delta, 'delta')
    scale_value = _as_float(scale, 'scale')
    if scale_value <= 0.0:
        raise ValueError('scale must be greater than 0')
    loss = max(0.0, delta_value) / scale_value
    if loss < 0.0:
        loss = 0.0
    elif loss > 1.0:
        loss = 1.0
    return float(loss)


def fold_stability(reference, mutant, scale=20.0):
    reference_value = _finite_float(reference, 'reference')
    mutant_value = _finite_float(mutant, 'mutant')
    delta = delta_plddt(reference_value, mutant_value)
    loss = stabilisation_loss(delta, scale)
    if delta > 0.0:
        direction = 'destabilised'
    elif delta < 0.0:
        direction = 'stabilised'
    else:
        direction = 'neutral'
    return {
        'reference': reference_value,
        'mutant': mutant_value,
        'delta': delta,
        'stabilisation_loss': loss,
        'direction': direction,
    }


def describe(stability):
    reference = float(stability['reference'])
    mutant = float(stability['mutant'])
    delta = float(stability['delta'])
    loss = float(stability['stabilisation_loss'])
    direction = stability['direction']
    return 'ref={:.1f} mut={:.1f} delta={:+.1f} loss={:.2f} {}'.format(
        reference, mutant, delta, loss, direction
    )
