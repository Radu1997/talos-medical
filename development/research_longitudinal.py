"""Local bridge for reviewed public-corpus aggregate longitudinal rules."""
import hashlib
import json
import sqlite3

from .specialist_artifacts import assess_artifact
from .specialists import SpecialistHarness


RULE_PATH = 'data/research/longitudinal-public-rules.json'
FOLD_AUDIT_PATH = 'experiments/evidence-variants-longitudinal/fold-eligibility-audit.json'
MOLECULAR_AUDIT_PATH = 'experiments/evidence-variants-longitudinal/molecular-state-audit.json'
MOLECULAR_LIVE_SUMMARY_PATH = 'experiments/evidence-variants-longitudinal/molecular-state-live-summary.json'


def _load_reviewed(root):
    path = root / RULE_PATH
    if not path.exists():
        raise ValueError('reviewed_public_longitudinal_rules_missing')
    raw = path.read_bytes()
    payload = json.loads(raw)
    verdict = assess_artifact('longitudinal_rule_set', payload)
    if verdict['status'] != 'ready':
        raise ValueError('reviewed_public_longitudinal_rules_invalid')
    return payload, hashlib.sha256(raw).hexdigest()


def _load_fold_audit(root):
    path = root / FOLD_AUDIT_PATH
    if not path.exists():
        return {'status': 'not_materialized'}
    value = json.loads(path.read_text(encoding='utf-8'))
    required = {
        'status': 'valid', 'patients': 128, 'timestamps': 1280,
        'fold_eligibility_records': 1280, 'careplans': 256,
        'patient_facts_modified': False, 'sequences_included': False,
        'synthetic_data_labeled_observed': False, 'gpu_jobs_launched': 0,
    }
    if any(value.get(key) != expected for key, expected in required.items()):
        raise ValueError('longitudinal_fold_eligibility_audit_invalid')
    if value.get('verified_mapping_timepoints', 0) + value.get('synthetic_altered_mapping_timepoints', 0) != 1280:
        raise ValueError('longitudinal_fold_eligibility_coverage_incomplete')
    return {key: value[key] for key in (
        'status', 'patients', 'timestamps', 'fold_eligibility_records',
        'verified_mapping_timepoints', 'synthetic_altered_mapping_timepoints',
        'completed_model_artifacts', 'patient_facts_modified', 'sequences_included',
        'synthetic_data_labeled_observed', 'gpu_jobs_launched')}


def _load_molecular_audit(root):
    path = root / MOLECULAR_AUDIT_PATH
    if not path.exists():
        return {'status': 'not_materialized'}
    value = json.loads(path.read_text(encoding='utf-8'))
    required = {
        'status': 'valid', 'patients': 128, 'timestamps': 1280, 'molecular_states': 1280,
        'minimum_variants_per_state': 2, 'careplans': 256,
        'patient_facts_modified': False, 'sequences_included': False,
        'temporal_states_observed': False, 'treatment_administration_inferred': False,
        'gpu_jobs_launched': 0,
    }
    if any(value.get(key) != expected for key, expected in required.items()):
        raise ValueError('longitudinal_molecular_state_audit_invalid')
    if not isinstance(value.get('molecular_variant_states'), int) or value['molecular_variant_states'] < 2560:
        raise ValueError('longitudinal_molecular_state_coverage_incomplete')
    return {key: value[key] for key in (
        'status', 'patients', 'timestamps', 'molecular_states', 'molecular_variant_states',
        'molecular_events', 'protein_abundance_states', 'gene_expression_measurements',
        'minimum_variants_per_state', 'patient_facts_modified', 'sequences_included',
        'temporal_states_observed', 'treatment_administration_inferred', 'gpu_jobs_launched')}


def _load_molecular_live_summary(root):
    path = root / MOLECULAR_LIVE_SUMMARY_PATH
    if not path.exists():
        return {'status': 'not_materialized'}
    value = json.loads(path.read_text(encoding='utf-8'))
    required = {
        'status': 'valid', 'patients': 128, 'timestamps': 1280, 'molecular_states': 1280,
        'minimum_variants_per_state': 2, 'careplan_proposal_indices': [3, 7],
        'administered_therapy_inferred': False, 'temporal_states_observed': False,
        'patient_facts_modified': False, 'gpu_jobs_launched': 0, 'external_requests': 0,
    }
    preservation = value.get('source_fact_preservation')
    if any(value.get(key) != expected for key, expected in required.items()):
        raise ValueError('longitudinal_molecular_live_summary_invalid')
    if not isinstance(value.get('source_resources_preserved'), int) or value['source_resources_preserved'] <= 0:
        raise ValueError('longitudinal_source_fact_preservation_missing')
    if not isinstance(preservation, dict) or preservation.get('all_preserved') is not True or preservation.get('digest_algorithm') != 'sha256-canonical-json':
        raise ValueError('longitudinal_source_fact_preservation_invalid')
    digest = preservation.get('cohort_digest')
    if not isinstance(digest, str) or len(digest) != 64 or any(char not in '0123456789abcdef' for char in digest):
        raise ValueError('longitudinal_source_fact_digest_invalid')
    return value


def public_evidence_handler(root, stop_event):
    def run(task):
        if stop_event.is_set():
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'stopped_before_public_evidence_review'}
        try:
            payload, digest = _load_reviewed(root)
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            return {'task_id': task['id'], 'status': 'failed', 'reason': str(exc)}
        if stop_event.is_set():
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'stopped_before_public_evidence_commit'}
        message_id = SpecialistHarness(root).send('research', 'training_data', 'longitudinal_rule_set', payload)
        with sqlite3.connect(root / 'data/development-agent/specialists.sqlite') as db:
            db.execute('CREATE TABLE IF NOT EXISTS longitudinal_public_evidence(digest TEXT PRIMARY KEY,message_id TEXT,summary TEXT)')
            summary = {'timestamp_count': 10, 'careplan_indices': [3, 7], 'observation_catalog_size': len(payload['observation_catalog']),
                       'source_refs': len(payload['source_refs']), 'patient_facts_modified': False, 'external_requests': 0}
            db.execute('INSERT OR IGNORE INTO longitudinal_public_evidence VALUES(?,?,?)', (digest, message_id, json.dumps(summary)))
        return {'task_id': task['id'], 'status': 'completed', 'evidence': summary,
                'interpretation': 'Reviewed public aggregate rules only; no patient data was retrieved or modified.'}
    return run


def training_bridge_handler(root, stop_event):
    def run(task):
        if stop_event.is_set():
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'stopped_before_training_bridge'}
        harness = SpecialistHarness(root)
        with harness.db() as db:
            rows = db.execute("SELECT id,payload FROM messages WHERE sender='research' AND recipient='training_data' AND kind='longitudinal_rule_set' ORDER BY created").fetchall()
        if len(rows) != 1:
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'exactly_one_reviewed_longitudinal_rule_set_required'}
        payload = json.loads(rows[0][1])
        if assess_artifact('longitudinal_rule_set', payload)['status'] != 'ready':
            return {'task_id': task['id'], 'status': 'failed', 'reason': 'longitudinal_rule_set_not_ready'}
        try:
            fold_eligibility = _load_fold_audit(root)
            molecular_states = _load_molecular_audit(root)
            molecular_live_summary = _load_molecular_live_summary(root)
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            return {'task_id': task['id'], 'status': 'failed', 'reason': str(exc)}
        binding = {'message_id': rows[0][0], 'timestamp_count': 10, 'careplan_indices': [3, 7],
                   'observation_catalog': payload['observation_catalog'], 'observation_catalog_size': len(payload['observation_catalog']), 'status': 'ready_for_local_synthesis',
                   'patient_fact': False, 'fetch_during_patient_processing': False,
                   'fold_eligibility': fold_eligibility, 'molecular_states': molecular_states,
                   'molecular_state_live_summary': molecular_live_summary}
        with harness.db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS longitudinal_training_bindings(message_id TEXT PRIMARY KEY,binding TEXT)')
            db.execute('INSERT OR REPLACE INTO longitudinal_training_bindings VALUES(?,?)', (rows[0][0], json.dumps(binding)))
        return {'task_id': task['id'], 'status': 'completed', 'evidence': binding,
                'interpretation': 'Training-data boundary prepared; synthesis and synthetic fold mappings remain explicitly simulated and local.'}
    return run
