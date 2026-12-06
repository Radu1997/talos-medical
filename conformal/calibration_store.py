"""Load and persist reviewed calibration policies, with strict split separation."""
import json
from pathlib import Path
from .adaptive_domains import AdaptiveCoverage


def load_policy(path, domain):
    path = Path(path)
    if not path.exists():
        return AdaptiveCoverage(domain)
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema') != 'onkorag-adaptive-coverage-v1' or data.get('domain') != domain:
        raise ValueError('Invalid calibration artifact')
    policy = AdaptiveCoverage(domain, alpha=data['alpha'], gamma=data['gamma'], minimum_calibration=data['minimum_calibration'])
    for record in data['reviews']:
        policy.observe_review(record['id'], record['score'], independent_review=True, label_source='independent_ground_truth')
    return policy


def import_reviews(path, domain, reviews, *, allowed_calibration_ids, forbidden_ids):
    """Ingest pre-scored independent reviews from a dedicated calibration split."""
    path = Path(path)
    data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'schema':'onkorag-adaptive-coverage-v1','domain':domain,'alpha':.1,'gamma':.01,'minimum_calibration':30,'reviews':[]}
    policy = load_policy(path, domain)
    allowed, forbidden = set(allowed_calibration_ids), set(forbidden_ids)
    if allowed & forbidden:
        raise ValueError('Calibration and evaluation IDs overlap')
    for item in reviews:
        if item.get('patient_id') not in allowed or item.get('patient_id') in forbidden:
            raise ValueError('Review patient is outside the calibration split')
        if item.get('independent_review') is not True or item.get('label_source') != 'independent_ground_truth' or not item.get('source') or not item.get('score_definition'):
            raise ValueError('Review requires independent provenance and a score definition')
        if data['reviews'] and item['score_definition'] != data['reviews'][0]['score_definition']:
            raise ValueError('Cannot mix nonconformity score definitions')
        policy.observe_review(item['id'], item['score'], independent_review=True, label_source='independent_ground_truth')
        data['reviews'].append(item)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False), encoding='utf-8')
    temporary.replace(path)
    return policy.report()
