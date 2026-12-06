import math

E = 2.718281828459045

def _require_finite(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError

def _require_finite_positive(x):
    _require_finite(x)
    if x <= 0:
        raise ValueError

def _require_finite_nonnegative(x):
    _require_finite(x)
    if x < 0:
        raise ValueError

def _require_finite_or_none(x):
    if x is not None:
        _require_finite(x)

def adjustment(A, B, M, beta_A, beta_B, beta_M, B_bar):
    _require_finite_or_none(A)
    _require_finite_or_none(B)
    _require_finite(M)
    _require_finite(beta_A)
    _require_finite(beta_B)
    _require_finite(beta_M)
    _require_finite(B_bar)
    result = beta_M * M
    if A is not None:
        result += beta_A * A
    if B is not None:
        result += beta_B * (B - B_bar)
    return float(result)

def adjusted_rates(decay, growth, adjustment):
    _require_finite_positive(decay)
    _require_finite_positive(growth)
    _require_finite(adjustment)
    adjusted_decay = decay * (E ** adjustment)
    adjusted_growth = growth * (E ** (-adjustment))
    return (float(adjusted_decay), float(adjusted_growth))

def kinetic_burden(day, baseline, horizon, shrinking_fraction, decay, growth):
    _require_finite_nonnegative(day)
    _require_finite_positive(baseline)
    _require_finite_positive(horizon)
    _require_finite(shrinking_fraction)
    if shrinking_fraction < 0 or shrinking_fraction > 1:
        raise ValueError
    _require_finite_positive(decay)
    _require_finite_positive(growth)
    t = day / horizon
    term1 = shrinking_fraction * (E ** (-decay * t))
    term2 = (1 - shrinking_fraction) * (E ** (growth * t))
    return float(baseline * (term1 + term2))

def simulate_days(days, baseline, horizon, shrinking_fraction, decay, growth):
    if not isinstance(days, list) or len(days) == 0:
        raise ValueError
    _require_finite_positive(baseline)
    _require_finite_positive(horizon)
    _require_finite(shrinking_fraction)
    if shrinking_fraction < 0 or shrinking_fraction > 1:
        raise ValueError
    _require_finite_positive(decay)
    _require_finite_positive(growth)
    prev = None
    for day in days:
        _require_finite_nonnegative(day)
        if prev is not None and day <= prev:
            raise ValueError
        prev = day
    result = []
    for day in days:
        result.append(kinetic_burden(day, baseline, horizon, shrinking_fraction, decay, growth))
    return result