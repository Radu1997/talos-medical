import re

_VERSIONED = re.compile(r'^[^\s]+\.[0-9]+$')

def project_fold_eligible_states(timeline):
    if not isinstance(timeline, list):
        raise ValueError('timeline must be a list')
    out = []
    for state in timeline:
        if not isinstance(state, dict):
            raise ValueError('each state must be a dict')
        index = state.get('index')
        if not isinstance(index, int) or isinstance(index, bool):
            raise ValueError('index must be an int')
        if index < 0 or index > 9:
            raise ValueError('index out of range 0..9')
        molecular_state = state.get('molecular_state')
        if not isinstance(molecular_state, dict):
            raise ValueError('molecular_state must be a dict')
        variants = molecular_state.get('variants')
        if not isinstance(variants, list):
            raise ValueError('variants must be a list')
        mappings = []
        for variant in variants:
            if not isinstance(variant, dict):
                continue
            if variant.get('verification_status') != 'verified':
                continue
            mapping = variant.get('mapping')
            if not isinstance(mapping, dict):
                continue
            transcript_id = variant.get('transcript_id')
            protein_id = variant.get('protein_id')
            if not isinstance(transcript_id, str) or transcript_id == '':
                continue
            if _VERSIONED.fullmatch(transcript_id) is None:
                continue
            if not isinstance(protein_id, str) or protein_id == '':
                continue
            if _VERSIONED.fullmatch(protein_id) is None:
                continue
            projected = dict(mapping)
            projected['verification_status'] = 'verified'
            projected['transcript_id'] = transcript_id
            projected['protein_id'] = protein_id
            mappings.append(projected)
        out.append({
            'case_id': state.get('case_id'),
            'index': index,
            'timestamp': state.get('timestamp'),
            'phase_status': molecular_state.get('phase_status'),
            'complete_patient_haplotype': molecular_state.get('complete_patient_haplotype'),
            'evidence_kind': 'reviewed_synthetic_variant',
            'mappings': mappings,
        })
    return out
