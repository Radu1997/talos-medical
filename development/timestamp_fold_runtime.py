"""Expose cached longitudinal fold links without sequence material or inference."""
import json
import re

from onkorag.integrations.fold_uncertainty_summary import summarize_uncertainty


def _public_mapping_summary(row):
    if not isinstance(row, dict):
        return None
    mutation = row.get('mutation')
    if not isinstance(mutation, dict):
        mutation = {}
    return {**{key: row[key] for key in ('job_id', 'eligibility', 'gene', 'transcript', 'protein_id', 'uniprot',
                                          'reference_sequence_sha256', 'mutant_sequence_sha256', 'evidence_kind',
                                          'synthetic', 'patient_specific_structure', 'represents_complete_haplotype')
               if key in row},
            **{key: row[key] for key in ('clone_fraction', 'clonal_status') if key in row},
            'mutation': {key: mutation[key] for key in ('residue', 'position', 'reference', 'alternate', 'label', 'kind')
                         if key in mutation}}


def _public_clonal_variant(row):
    if not isinstance(row, dict):
        return None
    return {key: row[key] for key in ('variant_id', 'gene', 'mutation_label', 'present_in_scenario',
                                      'clone_fraction', 'clone_fraction_status', 'structural_status', 'synthetic',
                                      'observed_at_timestamp', 'sequence_morphed') if key in row}


def load_timestamp_folds(root, dataset_root, case_id):
    if not isinstance(case_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', case_id):
        raise ValueError('Invalid case ID')
    clonal_index = dataset_root / 'timestamp-clonal-fold-index.json'
    exact_index = dataset_root / 'timestamp-mapping-index.json'
    index = (clonal_index if clonal_index.is_file() else exact_index if exact_index.is_file()
             else dataset_root / 'timestamp-fold-index.json')
    if not index.is_file():
        return {'status': 'unresolved', 'variants': [], 'timestamp_links': []}
    payload = json.loads(index.read_text(encoding='utf-8'))
    links = [row for row in payload.get('timestamp_folds', []) if row.get('case_id') == case_id]
    if len(links) != 10 or [row.get('index') for row in links] != list(range(10)):
        return {'status': 'unresolved', 'variants': [], 'timestamp_links': []}
    job_ids = []
    exact_job_ids = set()
    for row in links:
        for job_id in row.get('job_ids', []):
            if isinstance(job_id, str) and re.fullmatch(r'[a-f0-9]{24}', job_id) and job_id not in job_ids:
                job_ids.append(job_id)
                exact_job_ids.add(job_id)
    legacy_index = dataset_root / 'timestamp-fold-index.json'
    if index != legacy_index and legacy_index.is_file():
        try:
            legacy_payload = json.loads(legacy_index.read_text(encoding='utf-8'))
            legacy_links = [row for row in legacy_payload.get('timestamp_folds', []) if row.get('case_id') == case_id]
            if len(legacy_links) == 10:
                for row in legacy_links:
                    for job_id in row.get('job_ids', []):
                        if isinstance(job_id, str) and re.fullmatch(r'[a-f0-9]{24}', job_id) and job_id not in job_ids:
                            job_ids.append(job_id)
        except (OSError, ValueError, TypeError):
            pass
    variants = []
    for job_id in job_ids:
        try:
            artifact = json.loads((root / 'data/mutant-fold-jobs' / job_id / 'result.json').read_text(encoding='utf-8'))
        except (OSError, ValueError, TypeError):
            continue
        if artifact.get('job_id') != job_id or artifact.get('status') != 'completed':
            continue
        backbone = [{key: residue[key] for key in ('xyz', 'chain', 'residue', 'amino_acid', 'insertion_code', 'plddt') if key in residue}
                    for residue in artifact.get('backbone', []) if isinstance(residue, dict)]
        if not backbone:
            continue
        pae = artifact.get('uncertainty', {}).get('pae', {})
        summary = summarize_uncertainty(backbone, pae.get('matrix') if pae.get('status') == 'available' else None)
        mutation = artifact.get('mutation', {})
        provenance = artifact.get('provenance', {})
        variant = {'job_id': job_id, 'status': 'completed', 'backbone': backbone,
                         'gene': provenance.get('gene'), 'mutation': {key: mutation[key] for key in ('residue', 'reference', 'alternate', 'label') if key in mutation},
                         'model_version': artifact.get('model_version'), 'patient_specific': False,
                         'observed_at_timestamp': False, 'complete_patient_haplotype': False,
                         'uncertainty_summary': summary}
        if job_id not in exact_job_ids:
            variant['mapping_provenance_status'] = 'legacy_unversioned'
            variant['visualization_only'] = True
        variants.append(variant)
    basis = links[0].get('basis')
    scenarios = {row.get('scenario_id'): row for row in payload.get('synthetic_scenarios', [])
                 if isinstance(row, dict) and isinstance(row.get('scenario_id'), str)}
    scenario = scenarios.get(links[0].get('scenario_id'))
    synthetic = ((isinstance(basis, str) and 'synthetic' in basis)
                 or (isinstance(scenario, dict) and scenario.get('observed') is False)
                 or any(item.get('synthetic') is True for row in links
                        for item in row.get('mapping_summaries', []) if isinstance(item, dict)))
    public_links = [{**{key: row[key] for key in ('index', 'timestamp', 'basis', 'job_ids', 'scenario_id',
                                               'policy_version', 'observed_at_timestamp', 'observed_variant',
                                               'patient_specific', 'interpretation', 'mapping_status', 'mapping_count',
                                               'eligibility_counts', 'phase_status', 'source_complete_patient_haplotype',
                                               'fold_represents_complete_haplotype', 'active_clone_count',
                                               'unresolved_active_clone_count', 'structural_state_changed_from_previous',
                                               'treatment_phase', 'treatment_administered', 'progression_labels') if key in row},
                     'mapping_summaries': [clean for clean in
                                           (_public_mapping_summary(item) for item in row.get('mapping_summaries', []))
                                           if clean is not None],
                     'clonal_variants': [clean for clean in
                                         (_public_clonal_variant(item) for item in row.get('clonal_variants', []))
                                         if clean is not None]}
                    for row in links]
    interpretation = links[0].get('interpretation')
    if any(variant.get('visualization_only') is True for variant in variants):
        interpretation = ('Completed legacy structure remains visualization-only because exact versioned transcript/protein provenance is unavailable; '
                          'timestamp mapping eligibility remains unresolved.')
    elif not isinstance(interpretation, str) or not interpretation:
        interpretation = ('Fold derived from an explicitly synthetic altered molecular record; the variant was not observed in this patient.'
                          if synthetic else 'Cached case-linked baseline fold carried across the synthetic timeline.')
    audit = payload.get('mapping_audit')
    public_audit = ({key: audit[key] for key in ('status', 'patients', 'states', 'completed_reuse_states',
                                                 'new_verified_eligible_states', 'empty_or_unresolved_states',
                                                 'unique_content_candidates', 'bounded_queue_count', 'deferred_count',
                                                 'sequences_included', 'gpu_jobs_launched') if key in audit}
                    if isinstance(audit, dict) else None)
    unresolved_exact = any(row.get('mapping_status') == 'no_verified_protein_variant' for row in links)
    status = 'partial' if variants and unresolved_exact else 'completed' if variants else 'unresolved'
    return {'status': status, 'variants': variants,
            'timestamp_links': public_links, 'mapping_basis': basis, 'synthetic': synthetic,
            'mapping_coverage': public_audit,
            'scenario': ({key: scenario[key] for key in ('scenario_id', 'policy_version', 'scenario_kind', 'gene',
                                                          'reference_identity', 'mutation', 'reference_sequence_sha256',
                                                          'mutant_sequence_sha256', 'evidence_sources', 'interpretation')
                          if key in scenario} if scenario else None),
            'interpretation': interpretation}
