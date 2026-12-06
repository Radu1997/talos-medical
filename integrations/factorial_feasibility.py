import math

def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

def _is_positive_number(x):
    return _is_number(x) and x > 0

def interaction_contrast(vehicle, a, b, ab):
    if not (_is_number(vehicle) and _is_number(a) and _is_number(b) and _is_number(ab)):
        raise ValueError('all inputs must be finite non-bool numbers')
    return float(ab - a - b + vehicle)

def minimum_replicates(effect, sd, z_alpha=1.96, z_power=0.84):
    if not _is_number(effect) or effect == 0:
        raise ValueError('effect must be a finite non-zero non-bool number')
    if not _is_positive_number(sd):
        raise ValueError('sd must be a finite positive non-bool number')
    if not _is_positive_number(z_alpha):
        raise ValueError('z_alpha must be a finite positive non-bool number')
    if not _is_positive_number(z_power):
        raise ValueError('z_power must be a finite positive non-bool number')
    n_float = 2 * ((z_alpha + z_power) * sd / abs(effect)) ** 2
    n = int(n_float)
    if n_float > n:
        n += 1
    return n

def feasibility(effect, sd, max_replicates, z_alpha=1.96, z_power=0.84):
    if not (isinstance(max_replicates, int) and not isinstance(max_replicates, bool) and max_replicates > 0):
        raise ValueError('max_replicates must be a positive non-bool int')
    n = minimum_replicates(effect, sd, z_alpha, z_power)
    if n <= max_replicates:
        return {'status': 'feasible', 'minimum_replicates': n}
    return {'status': 'underpowered', 'minimum_replicates': n}