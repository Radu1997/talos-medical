'''Pure construction of a `study` specialist artifact for one decision context.

The study states a bounded research hypothesis, the cohort identifiers it draws
on, its endpoint and time origin, and explicit uncertainty. It does not estimate
an effect and never promotes a hypothesis to clinical evidence.
'''
import hashlib
import json
import re
from datetime import date


def _clean(value):
    return isinstance(value, str) and value != '' and value.strip() == value


def _deepcopy(value):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            result[key] = _deepcopy(item)
        return result
    if isinstance(value, list):
        result = []
        for item in value:
            result.append(_deepcopy(item))
        return result
    return value


def _is_valid_iso_date(value):
    if not _clean(value):
        return False
    if re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value) is None:
        return False
    date.fromisoformat(value)
    return True


def build_study_artifact(study, context):
    '''Return a study payload or raise ValueError.

    study   : {study_id, hypothesis, cohort_ids, endpoint, time_origin,
               analysis, interpretation, uncertainty, sources}
    context : {case_id, target_id, drug_id, decision_date, input_hash}
    '''
    if not isinstance(study, dict):
        raise ValueError('study must be a dict')
    required_study_keys = [
        'study_id',
        'hypothesis',
        'cohort_ids',
        'endpoint',
        'time_origin',
        'analysis',
        'interpretation',
        'uncertainty',
        'sources',
    ]
    if len(study.keys()) != len(required_study_keys):
        raise ValueError('study must contain exactly the required keys')
    for key in required_study_keys:
        if key not in study:
            raise ValueError('study must contain exactly the required keys')

    for key in ['study_id', 'hypothesis', 'endpoint', 'analysis', 'interpretation']:
        if not _clean(study[key]):
            raise ValueError('study_id, hypothesis, endpoint, analysis and interpretation must be non-empty clean strings')

    cohort_ids = study['cohort_ids']
    if not isinstance(cohort_ids, list) or len(cohort_ids) == 0:
        raise ValueError('cohort_ids must be a non-empty list')
    seen_cohort_ids = []
    for item in cohort_ids:
        if not _clean(item):
            raise ValueError('cohort_ids must contain only non-empty clean strings')
        if item in seen_cohort_ids:
            raise ValueError('cohort_ids must be unique')
        seen_cohort_ids.append(item)

    time_origin = study['time_origin']
    if not _is_valid_iso_date(time_origin):
        raise ValueError('time_origin must be a valid YYYY-MM-DD date')

    uncertainty = study['uncertainty']
    if not isinstance(uncertainty, dict) or len(uncertainty) == 0:
        raise ValueError('uncertainty must be a non-empty dict')

    sources = study['sources']
    if not isinstance(sources, list) or len(sources) == 0:
        raise ValueError('sources must be a non-empty list')
    seen_sources = []
    for item in sources:
        if not _clean(item):
            raise ValueError('sources must contain only clean strings')
        if not item.startswith('https://'):
            raise ValueError('sources must each start with https://')
        if item in seen_sources:
            raise ValueError('sources must be unique')
        seen_sources.append(item)

    if not isinstance(context, dict):
        raise ValueError('context must be a dict')
    required_context_keys = [
        'case_id',
        'target_id',
        'drug_id',
        'decision_date',
        'input_hash',
    ]
    if len(context.keys()) != len(required_context_keys):
        raise ValueError('context must contain exactly the required keys')
    for key in required_context_keys:
        if key not in context:
            raise ValueError('context must contain exactly the required keys')

    for key in required_context_keys:
        value = context[key]
        if not _clean(value):
            raise ValueError('context values must be non-empty clean strings')

    decision_date = context['decision_date']
    if not _is_valid_iso_date(decision_date):
        raise ValueError('decision_date must be a valid YYYY-MM-DD date')

    input_hash = context['input_hash']
    if re.fullmatch(r'[0-9a-f]{64}', input_hash) is None:
        raise ValueError('input_hash must match [0-9a-f]{64}')

    return {
        'population': 'breast',
        'provenance': 'study:' + study['study_id'],
        'context': _deepcopy(context),
        'case_id': context['case_id'],
        'hypothesis': study['hypothesis'],
        'cohort_ids': study['cohort_ids'].copy(),
        'endpoint': study['endpoint'],
        'time_origin': study['time_origin'],
        'analysis': study['analysis'],
        'interpretation': study['interpretation'],
        'uncertainty': _deepcopy(study['uncertainty']),
        'sources': study['sources'].copy(),
        'synthetic_only': True,
        'clinical_ground_truth': False,
        'drug_effect_quantified': False,
    }