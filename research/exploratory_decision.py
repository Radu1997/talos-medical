"""Explicit demo decisions under uncertainty; never replaces a statistical verdict."""

from copy import deepcopy
from functools import lru_cache
import hashlib, json, math

VERSION = 'small-cohort-exploratory-v1'
DEFAULT_POLICY = {
    'version': VERSION,
    'enabled': False,
    'probability_threshold': 0.80,
    'minimum_response_difference': 0.05,
    'credible_mass': 0.95,
    'minimum_patients_per_arm': 3,
    'scope': 'synthetic_demo_only',
    'selection_context': 'Post-hoc exploratory policy; not confirmatory or conformally calibrated',
}


def validate_policy(policy):
    p = {**DEFAULT_POLICY, **policy}
    if p['version'] != VERSION or p['scope'] != 'synthetic_demo_only':
        raise ValueError('Unsupported decision policy')
    if 'populate_treatment_candidates' in p and type(p['populate_treatment_candidates']) is not bool:
        raise ValueError('populate_treatment_candidates must be boolean')
    if type(p['enabled']) is not bool:
        raise ValueError('enabled must be boolean')
    if (
        not 0.5 < p['probability_threshold'] < 1
        or not 0 <= p['minimum_response_difference'] < 1
        or not 0.5 <= p['credible_mass'] < 1
    ):
        raise ValueError('Invalid decision probability, difference or credible mass')
    if type(p['minimum_patients_per_arm']) is not int or p['minimum_patients_per_arm'] < 3:
        raise ValueError('Need at least three independent patients in each arm')
    return p


def load_policy(path):
    from pathlib import Path

    p = Path(path)
    return validate_policy(json.loads(p.read_text(encoding='utf8')) if p.exists() else {})


@lru_cache(maxsize=4096)
def _posterior(a, na, b, nb, prior, delta, mass):
    from scipy.special import betainc, betaln
    from scipy.integrate import quad
    from scipy.optimize import brentq

    aa, ab = a + prior, na - a + prior
    ba, bb = b + prior, nb - b + prior

    def pdf_b(x):
        if x <= 0 or x >= 1:
            return 0.0
        return math.exp((ba - 1) * math.log(x) + (bb - 1) * math.log1p(-x) - betaln(ba, bb))

    def cdf(z):
        if z <= -1:
            return 0.0
        if z >= 1:
            return 1.0
        # P(p_exposed - p_comparator <= z), integrating the comparator posterior.
        lo = max(0.0, -z)
        hi = min(1.0, 1 - z)
        integral = (
            quad(lambda x: pdf_b(x) * betainc(aa, ab, x + z), lo, hi, epsabs=1e-9, limit=150)[0]
            if lo < hi
            else 0.0
        )
        return min(1.0, max(0.0, integral + (1 - betainc(ba, bb, hi))))

    low = brentq(lambda z: cdf(z) - (1 - mass) / 2, -1.0, 1.0)
    high = brentq(lambda z: cdf(z) - (1 + mass) / 2, -1.0, 1.0)
    return {
        'prior_beta': [prior, prior],
        'posterior_mean_difference': aa / (aa + ab) - ba / (ba + bb),
        'credible_interval': [low, high],
        'credible_mass': mass,
        'p_exposed_higher': 1 - cdf(0),
        'p_exposed_higher_by_minimum': 1 - cdf(delta),
        'p_comparator_higher_by_minimum': cdf(-delta),
        'p_within_minimum_difference': cdf(delta) - cdf(-delta),
    }


def analyze(execution, policy):
    p = validate_policy(policy)
    if not p['enabled']:
        return None
    spec = execution.get('execution_spec', {})
    if (
        not execution.get('executed_at')
        or not execution.get('citable')
        or execution.get('analysis_unit') != 'patient'
        or not execution.get('protocol_hash')
        or not execution.get('record_hash')
        or execution.get('population_kind') != 'synthetic'
        or spec.get('exposure') != 'treatment_exposed'
        or spec.get('outcome') != 'response_observed'
    ):
        return None
    counts = tuple(
        execution.get(k) for k in ('matched_successes', 'matched_n', 'comparator_successes', 'comparator_n')
    )
    if any(type(v) is not int for v in counts):
        return None
    a, na, b, nb = counts
    if not (0 <= a <= na and 0 <= b <= nb) or min(na, nb) < p['minimum_patients_per_arm']:
        return None
    results = [
        deepcopy(_posterior(a, na, b, nb, prior, p['minimum_response_difference'], p['credible_mass']))
        for prior in (1.0, 0.5, 2.0)
    ]

    def choose(r):
        if r['p_exposed_higher_by_minimum'] >= p['probability_threshold']:
            return 'provisional_prefer_exposed'
        if r['p_comparator_higher_by_minimum'] >= p['probability_threshold']:
            return 'provisional_prefer_comparator'
        return 'no_clear_preference'

    choices = [choose(r) for r in results]
    decision = choices[0] if len(set(choices)) == 1 else 'prior_sensitive_no_preference'
    payload = {
        'counts': counts,
        'protocol_hash': execution['protocol_hash'],
        'record_hash': execution['record_hash'],
        'policy': p,
    }
    return {
        'version': VERSION,
        'policy': p,
        'counts': list(counts),
        'decision': decision,
        'posterior': results[0],
        'prior_sensitivity': results[1:],
        'prior_sensitive': len(set(choices)) > 1,
        'statistically_conclusive': False,
        'conformal_coverage': None,
        'basis_fingerprint': hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
        'scope': 'Exploratory response-only comparison of synthetic study arms; no individual eligibility, dose, toxicity or survival conclusion',
    }


def passage(result, arms, endpoint_label=None):
    r = result['posterior']
    a, na, b, nb = result['counts']
    lo, hi = r['credible_interval']
    exposed = arms.get('1', 'exposed arm')
    comparator = arms.get('0', 'comparator arm')
    chosen = {
        'provisional_prefer_exposed': f'provisionally favors the {exposed} study arm',
        'provisional_prefer_comparator': f'provisionally favors the {comparator} study arm',
        'no_clear_preference': 'finds no clear preference',
        'prior_sensitive_no_preference': 'withholds a preference because it changes with the prior',
    }[result['decision']]
    text = (
        f"Exploratory synthetic comparison: {exposed} has {a}/{na} responses and {comparator} has {b}/{nb}. "
        f"The demo decision rule {chosen}. "
        f"Posterior probability of a higher response rate for {exposed}: {r['p_exposed_higher']:.1%}. "
        f"Posterior mean response difference ({exposed} minus {comparator}): {100 * r['posterior_mean_difference']:.1f} percentage points; "
        f"{r['credible_mass']:.0%} credible interval [{100 * lo:.1f}, {100 * hi:.1f}] percentage points. "
        f"The rule requires probability at least {result['policy']['probability_threshold']:.0%} of a response difference greater than "
        f"{100 * result['policy']['minimum_response_difference']:.0f} percentage points, consistently across Beta(1,1), Beta(0.5,0.5) and Beta(2,2) priors. "
        "This post-hoc exploratory decision does not establish statistical significance, clinical suitability or dose and has no calibrated conformal coverage."
    )
    if endpoint_label:
        text = (
            text.replace('responses', endpoint_label + ' observations')
            .replace('response rate', endpoint_label + ' rate')
            .replace('response difference', endpoint_label + ' difference')
        )
    return text


def attach(execution, registry, policy):
    """Add a separately labelled analysis; existing interval and verdict remain untouched."""
    result = analyze(execution, policy)
    if result is not None:
        result['evidence_passage'] = passage(result, registry.get('arms', {}), registry.get('endpoint_label'))
        execution['exploratory_decision'] = result
        execution['evidence_passage'] += ' ' + result['evidence_passage']
    return execution


def verified_decision(study):
    x = study.get('sqlite_execution', {})
    stored = x.get('exploratory_decision')
    if not isinstance(stored, dict):
        return None
    registry = study.get('protocol', {}).get('benchmark_registration', {})
    if registry.get('version') != 'registered-treatment-demo-v1':
        return None
    try:
        current = analyze(x, stored['policy'])
    except (KeyError, TypeError, ValueError):
        return None
    if current is None:
        return None
    current['evidence_passage'] = passage(current, registry.get('arms', {}), registry.get('endpoint_label'))
    if not equivalent_result(stored, current) or current['evidence_passage'] not in x.get(
        'evidence_passage', ''
    ):
        return None
    return current


def can_draft(study):
    from .study_conclusion import is_conclusive

    return is_conclusive(study) or verified_decision(study) is not None


def attach_evidence_field(fields, studies):
    """Compile checked numerical results, not a free-form therapeutic recommendation."""
    from onkorag.training.field_scores import atomic_claims

    findings = []
    citations = []
    uncertainty = []
    for s in studies:
        result = verified_decision(s)
        x = s.get('sqlite_execution', {})
        if result is None or not x.get('execution_id'):
            continue
        text = result['evidence_passage']
        findings.append(text)
        citations.extend(
            {'id': 'study:' + x['execution_id'], 'claim': claim, 'exact_passage': text}
            for claim in atomic_claims(text)
        )
        uncertainty.append(result)
    if findings:
        fields['therapy.evidence'] = {
            'value': ' '.join(findings),
            'verification': 'accepted_evidence',
            'citations': citations,
            'evidence_level': 'exploratory_synthetic_comparison',
            'uncertainty': uncertainty,
            'compiled_from_executed_counts': True,
        }
    return fields


def equivalent_result(stored, current):
    """Only numerical posterior estimates tolerate cross-platform round-off."""
    import math

    def close(a, b):
        if isinstance(a, dict) and isinstance(b, dict):
            return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
        if isinstance(a, list) and isinstance(b, list):
            return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
        if (
            isinstance(a, (int, float))
            and not isinstance(a, bool)
            and isinstance(b, (int, float))
            and not isinstance(b, bool)
        ):
            return math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=0, abs_tol=1e-12)
        return a == b

    if stored.keys() != current.keys():
        return False
    return all(
        close(stored[k], current[k]) if k in ('posterior', 'prior_sensitivity') else stored[k] == current[k]
        for k in stored
    )
