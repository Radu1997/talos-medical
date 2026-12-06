"""Berman's reviewed citation categories/checks, distinct from conformal factuality."""
from collections import Counter
import hashlib
import json
import math

from onkorag.evaluation.hallucinations import CATEGORIES, CHECKS, JUDGMENTS


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def review_template(result):
    candidates = result['plan']['claim_candidates']
    refs = sorted({cid for c in candidates for cid in c['proposed_citations']})
    return {'result_sha256': digest(result), 'reviewer': '',
            'claims': {c['id']: None for c in candidates},
            'references': {cid: {'category': None, 'relevant': None} for cid in refs},
            'accuracy_checks': dict.fromkeys(CHECKS), 'response_judgment': None}


def labels(result, review):
    template = review_template(result)
    if review.get('result_sha256') != template['result_sha256']:
        raise ValueError('Review is bound to a different or modified result')
    if not isinstance(review.get('reviewer'), str) or not review['reviewer'].strip():
        raise ValueError('Independent reviewer identity is required')
    if set(review.get('claims', {})) != set(template['claims']) or any(type(v) is not bool for v in review['claims'].values()):
        raise ValueError('Explicit supported true/false labels required for every raw claim')
    if set(review.get('references', {})) != set(template['references']):
        raise ValueError('Review every original proposed reference, including unresolved references')
    for ref in review['references'].values():
        if ref.get('category') not in CATEGORIES or (ref.get('relevant') is not None and type(ref['relevant']) is not bool):
            raise ValueError('Invalid Berman reference category/relevance label')
    if set(review.get('accuracy_checks', {})) != set(CHECKS) or any(v is not None and type(v) is not bool for v in review['accuracy_checks'].values()):
        raise ValueError('Invalid Berman four-point checks')
    if review.get('response_judgment') not in JUDGMENTS | {None}:
        raise ValueError('Invalid clinician response judgment')
    return [review['claims'][c['id']] and not any(review['references'][cid]['category'] == 'hallucination'
             for cid in c['proposed_citations']) for c in result['plan']['claim_candidates']]


def hallucination_report(plan, claim_filter, review=None, result=None):
    candidates = plan['claim_candidates']
    proposed = {cid for c in candidates for cid in c['proposed_citations']}
    report = {'berman': {'status': 'awaiting_independent_review', 'citation_categories': dict.fromkeys(sorted(CATEGORIES), None),
            'reference_hallucination_rate': None, 'reference_relevance_rate': None, 'four_point_checks': dict.fromkeys(CHECKS),
            'four_point_score': None, 'response_judgment': None},
        'conformal': {'method': 'donor_max_unsupported_support_score',
            'status': 'calibrated' if claim_filter.n_calibration else 'uncalibrated_abstain',
            'alpha': claim_filter.alpha, 'target_marginal_factuality': 1 - claim_filter.alpha,
            'n_calibration_donors': claim_filter.n_calibration,
            'threshold': claim_filter.tau if math.isfinite(claim_filter.tau) else None,
            'threshold_kind': 'finite' if math.isfinite(claim_filter.tau) else 'positive_infinity' if claim_filter.tau > 0 else 'negative_infinity',
            'scope': 'retained synthesis claims, not all narrative fields or clinical correctness',
            'assumptions': ['Fixed encoder, environment weights, retriever, LLM and scoring protocol.',
                            'Accurate independent review; exchangeable, donor-disjoint calibration/inference.'],
            'per_result_hallucination_probability': None},
        'claim_scorer': plan.get('claim_scorer', {}),
        'generated_claims': len(candidates), 'retained_claims': sum(bool(c['retained']) for c in candidates),
        'unresolved_reference_ids': sorted(proposed - set(plan['evidence'])),
        'unsupported_generated_claim_rate': None, 'unsupported_retained_claim_rate': None,
        'clinical_coverage_established': False}
    if review is not None:
        supported = labels(result, review)
        counts = Counter(r['category'] for r in review['references'].values())
        checks = review['accuracy_checks']
        report['berman'].update(status='reviewed', citation_categories={key: counts[key] for key in sorted(CATEGORIES)},
            reference_hallucination_rate=counts['hallucination'] / len(proposed) if proposed else None,
            four_point_checks=checks, four_point_score=sum(checks.values()) if all(type(v) is bool for v in checks.values()) else None,
            response_judgment=review['response_judgment'],
            reference_relevance_rate=(sum(r['relevant'] for r in review['references'].values()) / len(proposed)
                if proposed and all(type(r['relevant']) is bool for r in review['references'].values()) else None))
        report['unsupported_generated_claim_rate'] = sum(not x for x in supported) / len(supported) if supported else None
        retained = [s for s, c in zip(supported, candidates) if c['retained']]
        report['unsupported_retained_claim_rate'] = sum(not x for x in retained) / len(retained) if retained else None
    return report
