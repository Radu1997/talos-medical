'''Canonical normalization of physics oracle outputs.'''
import math
import re


def _clean(value):
    return isinstance(value, str) and value != '' and value.strip() == value


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + ' must be a number')
    if not math.isfinite(value):
        raise ValueError(name + ' must be finite')
    return float(value)


def normalize_boltz(payload):
    if not isinstance(payload, dict):
        raise ValueError('payload must be a dict')
    if 'affinity_pred_value' not in payload:
        raise ValueError('affinity_pred_value missing')
    value = _number(payload['affinity_pred_value'], 'affinity_pred_value')

    if 'affinity_probability_binary' not in payload:
        raise ValueError('affinity_probability_binary missing')
    prob_raw = payload['affinity_probability_binary']
    if prob_raw is None:
        probability = None
    else:
        probability = _number(prob_raw, 'affinity_probability_binary')
        if not (0.0 <= probability <= 1.0):
            raise ValueError('affinity_probability_binary must be in [0,1]')

    if 'source' not in payload:
        raise ValueError('source missing')
    source = payload['source']
    if not _clean(source):
        raise ValueError('source must be a clean non-empty string')

    return {
        'source': 'boltz',
        'status': 'predicted',
        'method': 'boltz2_affinity',
        'affinity_log10_uM': value,
        'probability_binary': probability,
        'evidence_source': source,
        'scope': 'physics_derived; not a measurement',
    }


def normalize_xtb(payload):
    if not isinstance(payload, dict):
        raise ValueError('payload must be a dict')
    if 'barrier_kcal' not in payload:
        raise ValueError('barrier_kcal missing')
    barrier = _number(payload['barrier_kcal'], 'barrier_kcal')
    if barrier <= 0.0:
        raise ValueError('barrier_kcal must be positive')

    if 'level' not in payload:
        raise ValueError('level missing')
    level = payload['level']
    if not _clean(level):
        raise ValueError('level must be a clean non-empty string')

    if 'frames_source' not in payload:
        raise ValueError('frames_source missing')
    frames_source = payload['frames_source']
    if not _clean(frames_source):
        raise ValueError('frames_source must be a clean non-empty string')

    if 'frames' not in payload:
        raise ValueError('frames missing')
    frames_raw = payload['frames']
    if isinstance(frames_raw, bool) or not isinstance(frames_raw, int):
        raise ValueError('frames must be an int')
    if frames_raw <= 0:
        raise ValueError('frames must be greater than zero')
    frames = frames_raw

    return {
        'source': 'xtb',
        'status': 'computed',
        'method': 'xtb_barrier',
        'barrier_kcal': barrier,
        'level': level,
        'frames': frames,
        'evidence_source': frames_source,
        'scope': 'physics_derived; not a measurement',
    }


def normalize_fep(payload):
    if not isinstance(payload, dict):
        raise ValueError('payload must be a dict')
    if 'delta_g_kcal' not in payload:
        raise ValueError('delta_g_kcal missing')
    delta_g = _number(payload['delta_g_kcal'], 'delta_g_kcal')

    if 'error_kcal' not in payload:
        raise ValueError('error_kcal missing')
    error = _number(payload['error_kcal'], 'error_kcal')
    if error <= 0.0:
        raise ValueError('error_kcal must be positive')

    if 'method' not in payload:
        raise ValueError('method missing')
    method = payload['method']
    if not _clean(method):
        raise ValueError('method must be a clean non-empty string')

    if 'source' not in payload:
        raise ValueError('source missing')
    source = payload['source']
    if not _clean(source):
        raise ValueError('source must be a clean non-empty string')

    return {
        'source': 'fep',
        'status': 'computed',
        'method': method,
        'delta_g_kcal': delta_g,
        'error_kcal': error,
        'evidence_source': source,
        'scope': 'physics_derived; not a measurement',
    }
