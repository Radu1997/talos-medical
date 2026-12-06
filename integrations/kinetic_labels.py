"""Generate kinetic labels and fingerprint their generating procedure."""
import hashlib
import json
import math
import random

CONFIG = {
    'version': 'kinetic-labels-toy-v1',
    'seed': 20261127,
    'ki_log10_mean': -8.0,
    'ki_log10_sd': 0.7,
    'ki_min_M': 1e-10,
    'ki_max_M': 1e-4,
    'tier_log10_kinact': {
        '1': {'mean': -4.5, 'sd': 0.5},
        '2': {'mean': -3.0, 'sd': 0.5},
        '3': {'mean': -1.5, 'sd': 0.4},
    },
    'kinact_min_s': 1e-6,
    'kinact_max_s': 1.0,
    'efficiency_min': 1e2,
    'efficiency_max': 1e7,
    'max_attempts': 100,
}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def generator_hash():
    return hashlib.sha256(_canonical(CONFIG).encode('utf-8')).hexdigest()


def generate_kinetic_labels(records, seed=None):
    if not isinstance(records, list):
        raise ValueError('records must be a list')
    if seed is None:
        rng = random.Random(CONFIG['seed'])
    elif isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError('seed must be an int or None')
    else:
        rng = random.Random(seed)

    result = []
    g_hash = generator_hash()
    for record in records:
        if not isinstance(record, dict):
            raise ValueError('each record must be a dict')
        for key in ('drug', 'gene', 'hgvs', 'warhead'):
            if key not in record or not isinstance(record[key], str) or record[key].strip() == '':
                raise ValueError('record must contain clean non-empty string for ' + key)
        tier = record.get('tier')
        if isinstance(tier, bool) or not isinstance(tier, int) or tier < 1 or tier > 3:
            raise ValueError('tier must be an int 1..3')
        site_reactive = record.get('site_reactive')
        if site_reactive is not True and site_reactive is not False:
            raise ValueError('site_reactive must be exactly True or False')

        if site_reactive is False:
            result.append({
                'status': 'not_applicable',
                'reason': 'variant site is not reactive',
                'drug': record['drug'],
                'gene': record['gene'],
                'hgvs': record['hgvs'],
            })
            continue

        produced = False
        for _ in range(CONFIG['max_attempts']):
            log_ki = rng.gauss(CONFIG['ki_log10_mean'], CONFIG['ki_log10_sd'])
            ki = 10 ** log_ki
            if not (CONFIG['ki_min_M'] <= ki <= CONFIG['ki_max_M']):
                continue
            parameters = CONFIG['tier_log10_kinact'][str(tier)]
            log_k = rng.gauss(parameters['mean'], parameters['sd'])
            k_inact = 10 ** log_k
            if not (CONFIG['kinact_min_s'] <= k_inact <= CONFIG['kinact_max_s']):
                continue
            efficiency = k_inact / ki
            if not (CONFIG['efficiency_min'] <= efficiency <= CONFIG['efficiency_max']):
                continue
            result.append({
                'status': 'toy',
                'drug': record['drug'],
                'gene': record['gene'],
                'hgvs': record['hgvs'],
                'warhead': record['warhead'],
                'tier': record['tier'],
                'ki_M': ki,
                'k_inact_s': k_inact,
                'efficiency_M^-1_s^-1': efficiency,
                'assay': 'in_silico_toy',
                'source': CONFIG['version'],
                'generator_hash': g_hash,
            })
            produced = True
            break
        if not produced:
            result.append({
                'status': 'rejected',
                'reason': 'outside declared ranges',
                'drug': record['drug'],
                'gene': record['gene'],
                'hgvs': record['hgvs'],
            })
    return result
