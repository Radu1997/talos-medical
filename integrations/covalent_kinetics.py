"""Evaluate time-dependent inactivation under the supplied kinetic parameters."""
from onkorag.core.numbers import positive_number as _positive

_LN2 = 0.6931471805599453
_E = 2.718281828459045


def k_obs(ki_M, k_inact_s, inhibitor_M):
    ki = _positive(ki_M, "ki_M")
    k_inact = _positive(k_inact_s, "k_inact_s")
    inhibitor = _positive(inhibitor_M, "inhibitor_M")
    return k_inact * inhibitor / (ki + inhibitor)

def fraction_inactivated(ki_M, k_inact_s, inhibitor_M, time_s):
    ki = _positive(ki_M, "ki_M")
    k_inact = _positive(k_inact_s, "k_inact_s")
    inhibitor = _positive(inhibitor_M, "inhibitor_M")
    t = _positive(time_s, "time_s")
    obs = k_obs(ki, k_inact, inhibitor)
    return 1.0 - _E ** (-obs * t)

def time_to_half(ki_M, k_inact_s, inhibitor_M):
    ki = _positive(ki_M, "ki_M")
    k_inact = _positive(k_inact_s, "k_inact_s")
    inhibitor = _positive(inhibitor_M, "inhibitor_M")
    obs = k_obs(ki, k_inact, inhibitor)
    return _LN2 / obs

def inhibitor_for_half(ki_M, k_inact_s, time_s):
    ki = _positive(ki_M, "ki_M")
    k_inact = _positive(k_inact_s, "k_inact_s")
    t = _positive(time_s, "time_s")
    if k_inact * t <= _LN2:
        raise ValueError('no concentration reaches half inactivation at this time')
    return ki * _LN2 / (k_inact * t - _LN2)

def efficiency(ki_M, k_inact_s):
    ki = _positive(ki_M, "ki_M")
    k_inact = _positive(k_inact_s, "k_inact_s")
    return k_inact / ki
