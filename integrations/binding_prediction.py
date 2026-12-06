"""Represent a binding prediction with its supporting inputs."""
import math
import re
from datetime import date

CONTEXT_FIELDS = ('case_id', 'target_id', 'drug_id', 'decision_date', 'input_hash')
RECORD_FIELDS = ('status', 'model', 'predicted_log10_IC50_uM', 'affinity_probability_binary', 'input_sha256', 'sequence_sha256', 'msa', 'source')

def _clean(value):
    return isinstance(value, str) and value != '' and value.strip() == value

def _is_sha256(value):
    return _clean(value) and re.fullmatch(r'[0-9a-f]{64}', value) is not None

def _is_finite_number(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)

def _is_affinity(value):
    if value is None:
        return True
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    if not math.isfinite(value):
        return False
    return 0 <= value <= 1

def _validate_context(context):
    if not isinstance(context, dict):
        raise ValueError('context must be a dict')
    if len(context) != len(CONTEXT_FIELDS):
        raise ValueError('context must have exactly the required keys')
    for key in CONTEXT_FIELDS:
        if key not in context:
            raise ValueError('context missing required key')
    for key in CONTEXT_FIELDS:
        value = context[key]
        if not _clean(value):
            raise ValueError('context values must be clean non-empty strings')
    decision_date = context['decision_date']
    if re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', decision_date) is None:
        raise ValueError('decision_date must match YYYY-MM-DD')
    try:
        date.fromisoformat(decision_date)
    except ValueError:
        raise ValueError('decision_date must be a valid date')
    if re.fullmatch(r'[0-9a-f]{64}', context['input_hash']) is None:
        raise ValueError('input_hash must be a lowercase hex string of length 64')

def _validate_subject(subject, context):
    if not isinstance(subject, dict):
        raise ValueError('subject must be a dict')
    if 'case_id' not in subject or 'gene' not in subject:
        raise ValueError('subject missing required keys')
    if subject['case_id'] != context['case_id']:
        raise ValueError('subject.case_id must equal context.case_id')
    if subject['gene'] != context['target_id']:
        raise ValueError('subject.gene must equal context.target_id')

def _validate_record(record):
    if not isinstance(record, dict):
        raise ValueError('record must be a dict')
    for key in RECORD_FIELDS:
        if key not in record:
            raise ValueError('record missing required key')
    if record['status'] != 'computed':
        raise ValueError('record.status must be computed')
    if not _clean(record['model']):
        raise ValueError('record.model must be a clean non-empty string')
    if not _is_finite_number(record['predicted_log10_IC50_uM']):
        raise ValueError('record.predicted_log10_IC50_uM must be a finite number')
    if not _is_affinity(record['affinity_probability_binary']):
        raise ValueError('record.affinity_probability_binary must be None or a finite number between 0 and 1')
    if not _is_sha256(record['input_sha256']):
        raise ValueError('record.input_sha256 must be a clean sha256 hex string')
    if not _is_sha256(record['sequence_sha256']):
        raise ValueError('record.sequence_sha256 must be a clean sha256 hex string')
    if record['msa'] not in ('empty', 'server'):
        raise ValueError('record.msa must be empty or server')
    if not _clean(record['source']):
        raise ValueError('record.source must be a clean non-empty string')

def build_prediction_record(record, subject, context):
    _validate_context(context)
    _validate_subject(subject, context)
    _validate_record(record)
    if record['msa'] == 'empty':
        method = 'boltz2_affinity_single_sequence'
    else:
        method = 'boltz2_affinity_msa'
    return {
        'status': 'computed',
        'case_id': context['case_id'],
        'gene': subject['gene'],
        'model': record['model'],
        'predicted_log10_IC50_uM': record['predicted_log10_IC50_uM'],
        'affinity_probability_binary': record['affinity_probability_binary'],
        'input_sha256': record['input_sha256'],
        'sequence_sha256': record['sequence_sha256'],
        'msa': record['msa'],
        'source': record['source'],
        'method': method,
        'scope': 'prediction_not_measurement',
    }