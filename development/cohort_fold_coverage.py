"""Read-only cohort fold coverage and content-addressed candidate planning.

This module never submits inference.  It derives patient state from the durable
sequence mappings and fold artifacts so the UI can distinguish evidence gaps
from work that is ready, running, completed, or failed.
"""
import hashlib
import json
import re
import sqlite3
import time

from onkorag.integrations.mutant_fold_request import build_mutant_fold_request


MODEL_VERSION = 'boltz-2.2.1'

_FOLD_COVERAGE_CACHE = {}


def snapshot(root):
    """Cached read-only fold coverage (TTL 300s); recomputed only on cache miss."""
    key = str(root)
    hit = _FOLD_COVERAGE_CACHE.get(key)
    if hit is not None and time.monotonic() - hit[0] < 300:
        return hit[1]
    value = _snapshot(root)
    _FOLD_COVERAGE_CACHE[key] = (time.monotonic(), value)
    return value


def _job_key(payload):
    identity = {'boltz_payload': payload, 'model_version': MODEL_VERSION}
    body = json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(body.encode()).hexdigest()[:24]


def _artifact_status(root, key, reconciled_statuses):
    # Reconciliation validates the artifact before persisting these links.  Use
    # that compact index in live cohort views so a status refresh does not load
    # multi-megabyte PAE matrices for every patient.
    if key in reconciled_statuses:
        status = reconciled_statuses[key]
        if status == 'completed':
            return 'completed'
        if status in ('queued', 'running'):
            return 'folding'
        if status == 'failed':
            return 'failed'
        return 'mapping_ready'
    try:
        value = json.loads((root/'data/mutant-fold-jobs'/key/'result.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return 'mapping_ready'
    if not isinstance(value, dict):
        return 'mapping_ready'
    status = value.get('status')
    if status == 'completed':
        if value.get('job_id') == key and isinstance(value.get('backbone'), list) and value['backbone']:
            return 'completed'
        return 'mapping_ready'
    if status in ('queued', 'running'):
        return 'folding'
    if status == 'failed':
        return 'failed'
    return 'mapping_ready'


def _patient_status(candidate_states, unresolved_count):
    if 'folding' in candidate_states:
        return 'folding'
    if 'mapping_ready' in candidate_states:
        return 'mapping_ready'
    if 'failed' in candidate_states:
        return 'failed'
    if unresolved_count:
        return 'evidence_unavailable'
    if candidate_states and all(state == 'completed' for state in candidate_states):
        return 'completed'
    return 'no_protein_altering_variant'


def _snapshot(root):
    """Return sequence-free patient coverage and a deduplicated candidate queue."""
    database = root/'data/development-agent/specialists.sqlite'
    empty = {'status': 'not_started', 'patients': [], 'candidate_queue': [], 'summary': {
        'patients': 0, 'unique_candidates': 0, 'candidate_occurrences': 0}}
    if not database.is_file():
        return empty
    try:
        with sqlite3.connect(database.as_uri()+'?mode=ro', uri=True) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cohort_sequence_mapping'").fetchone():
                return empty
            rows = db.execute('SELECT case_id,result FROM cohort_sequence_mapping ORDER BY case_id').fetchall()
            reconciled_statuses = {}
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cohort_fold_results'").fetchone():
                for body, in db.execute('SELECT result FROM cohort_fold_results'):
                    try:
                        links = json.loads(body)
                    except (ValueError, TypeError):
                        continue
                    for link in links.get('variants', []) if isinstance(links, dict) else []:
                        if isinstance(link, dict) and isinstance(link.get('job_id'), str):
                            reconciled_statuses[link['job_id']] = link.get('status')
    except sqlite3.Error:
        return empty

    patients = []
    candidates = {}
    occurrence_count = 0
    for case_id, body in rows:
        if not isinstance(case_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', case_id):
            continue
        try:
            mapping = json.loads(body)
        except (ValueError, TypeError):
            mapping = {'structures': [], 'unresolved': [{'reason': 'mapping_record_invalid'}]}
        unresolved = mapping.get('unresolved') if isinstance(mapping.get('unresolved'), list) else []
        keys = []
        states = []
        for value in mapping.get('structures', []) if isinstance(mapping.get('structures'), list) else []:
            try:
                prepared = build_mutant_fold_request(value)
                key = _job_key(prepared['boltz_payload'])
            except (ValueError, TypeError, KeyError):
                unresolved.append({'reason': 'mutant_fold_input_unresolved'})
                continue
            state = _artifact_status(root, key, reconciled_statuses)
            occurrence_count += 1
            keys.append(key)
            states.append(state)
            row = candidates.setdefault(key, {'job_id': key, 'status': state, 'model_version': MODEL_VERSION,
                                                'occurrences': 0, 'patients': []})
            row['occurrences'] += 1
            if case_id not in row['patients']:
                row['patients'].append(case_id)
            # One durable artifact state applies to all identical sequence/model requests.
            row['status'] = state
        status = _patient_status(states, len(unresolved))
        patients.append({'case_id': case_id, 'status': status, 'candidate_job_ids': keys,
                         'candidate_count': len(keys), 'completed_candidate_count': states.count('completed'),
                         'unresolved_occurrences': len(unresolved),
                         'partial_coverage': bool(states.count('completed') and unresolved)})

    ordered_candidates = [candidates[key] for key in sorted(candidates)]
    status_counts = {name: 0 for name in ('no_protein_altering_variant', 'evidence_unavailable',
                                          'mapping_ready', 'folding', 'completed', 'failed')}
    for patient in patients:
        status_counts[patient['status']] += 1
    summary = {'patients': len(patients), 'unique_candidates': len(ordered_candidates),
               'candidate_occurrences': occurrence_count, 'patient_status_counts': status_counts,
               'patients_with_completed_fold': sum(bool(p['completed_candidate_count']) for p in patients),
               'fully_covered_patients': status_counts['completed'],
               'patients_with_partial_coverage': sum(p['partial_coverage'] for p in patients),
               'unresolved_occurrences': sum(p['unresolved_occurrences'] for p in patients)}
    return {'status': 'ready', 'patients': patients, 'candidate_queue': ordered_candidates, 'summary': summary,
            'interpretation': 'Sequence-free read-only plan. Candidate identity includes the full verified mutant payload and model version; no inference was submitted.'}
