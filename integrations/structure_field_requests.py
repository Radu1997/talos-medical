from copy import deepcopy


def missing_structure_fields(state):
    if not isinstance(state, dict):
        raise ValueError('state must be a dict')
    population = state.get('population')
    if population != 'breast':
        raise ValueError('population must be breast')
    case_id = state.get('case_id')
    if not isinstance(case_id, str) or case_id.strip() == '':
        raise ValueError('case_id must be a nonempty string')
    required = ['assembly', 'transcript_id', 'cds', 'protein_sequence', 'phase', 'residue_map', 'structure_path', 'structure_kind', 'uncertainty']
    methods = {
        'assembly': 'reference_lookup',
        'transcript_id': 'reference_lookup',
        'cds': 'reference_lookup',
        'protein_sequence': 'reference_lookup',
        'phase': 'record_unknown',
        'residue_map': 'reference_lookup',
        'structure_path': 'model_prediction',
        'structure_kind': 'model_prediction',
        'uncertainty': 'record_unknown',
    }
    requests = []
    for field in required:
        present = field in state
        value = state.get(field) if present else None
        missing = False
        if not present:
            missing = True
        elif value is None:
            missing = True
        elif isinstance(value, str) and value == '':
            missing = True
        elif isinstance(value, list) and len(value) == 0:
            missing = True
        elif isinstance(value, dict) and len(value) == 0:
            missing = True
        if missing:
            requests.append({
                'field': field,
                'recipient': 'research',
                'allow_synthetic': False,
                'method': methods[field],
            })
    return {
        'population': 'breast',
        'case_id': case_id,
        'requests': requests,
        'patient_specific': False,
        'provenance': 'missing_input_audit',
    }


def requests_from_runtime(runtime, case_id, population):
    if not isinstance(runtime, dict):
        raise ValueError('runtime must be a dict')
    if population != 'breast':
        raise ValueError('population must be breast')
    if not isinstance(case_id, str) or case_id.strip() == '':
        raise ValueError('case_id must be a nonempty string')
    rows = runtime.get('reference_transcripts')
    if not isinstance(rows, list):
        rows = []
    valid_rows = []
    for row in rows:
        if isinstance(row, dict):
            valid_rows.append(row)
    if len(valid_rows) == 0:
        valid_rows.append({})
    audits = []
    for row in valid_rows:
        state = {
            'population': population,
            'case_id': case_id,
        }
        status = row.get('status')
        if status == 'reference_only':
            assembly = row.get('assembly')
            if assembly is not None:
                state['assembly'] = assembly
            transcript = row.get('transcript')
            if transcript is not None:
                state['transcript_id'] = transcript
            cds = row.get('cds')
            if cds is not None:
                state['cds'] = cds
        codon_mapping = row.get('codon_mapping')
        if isinstance(codon_mapping, dict):
            if codon_mapping.get('status') == 'reference_mapped':
                residues = codon_mapping.get('residues')
                if residues is not None:
                    state['residue_map'] = residues
        variant_mapping = row.get('variant_mapping')
        if isinstance(variant_mapping, dict):
            if variant_mapping.get('status') == 'single_snv_applied':
                protein_sequence = variant_mapping.get('protein_sequence')
                if protein_sequence is not None:
                    state['protein_sequence'] = protein_sequence
                residue_mapping = variant_mapping.get('residue_mapping')
                if isinstance(residue_mapping, list) and len(residue_mapping) > 0:
                    state['residue_map'] = residue_mapping
        audit = missing_structure_fields(state)
        gene = row.get('gene')
        if isinstance(gene, str) and gene.strip() != '':
            audit['gene'] = gene
        else:
            audit['gene'] = None
        transcript_id = state.get('transcript_id')
        if transcript_id is None:
            audit['transcript_id'] = None
        else:
            audit['transcript_id'] = transcript_id
        scientific_requirements = []
        protein_sequence_status = row.get('protein_sequence_status')
        if protein_sequence_status != 'exact_cds_match':
            scientific_requirements.append({
                'field': 'reference_protein_match',
                'recipient': 'research',
                'method': 'reference_lookup',
                'allow_simulation_assumption': False,
                'patient_fact': False,
                'provenance_required': 'reference_database',
            })
        patient_isoform_verified = row.get('patient_isoform_verified')
        if patient_isoform_verified is not True:
            scientific_requirements.append({
                'field': 'patient_isoform_evidence',
                'recipient': 'research',
                'method': 'patient_assay_or_explicit_simulation',
                'allow_simulation_assumption': True,
                'patient_fact': False,
                'provenance_required': 'simulation_assumption',
            })
        variant_set_status = row.get('variant_set_status')
        if variant_set_status != 'complete':
            scientific_requirements.append({
                'field': 'complete_variant_set',
                'recipient': 'research',
                'method': 'patient_assay_or_explicit_simulation',
                'allow_simulation_assumption': True,
                'patient_fact': False,
                'provenance_required': 'simulation_assumption',
            })
        phase_status = row.get('phase_status')
        if phase_status != 'phased':
            scientific_requirements.append({
                'field': 'haplotype_phase',
                'recipient': 'research',
                'method': 'patient_assay_or_explicit_simulation',
                'allow_simulation_assumption': True,
                'patient_fact': False,
                'provenance_required': 'simulation_assumption',
            })
        audit['scientific_requirements'] = scientific_requirements
        if len(scientific_requirements) == 0:
            audit['structure_readiness'] = 'patient_sequence_ready'
        else:
            audit['structure_readiness'] = 'reference_only'
        audits.append(audit)
    return audits


def research_messages(runtime, case_id, population):
    audits = requests_from_runtime(runtime, case_id, population)
    messages = []
    for audit in audits:
        requests = audit.get('requests')
        if not isinstance(requests, list) or len(requests) == 0:
            continue
        payload = dict(audit)
        payload['hop'] = 0
        message = {
            'sender': 'variant_mapping',
            'recipient': 'research',
            'kind': 'field_request',
            'payload': payload,
        }
        messages.append(message)
    return messages


def attach_research_audit(runtime, case_id, population):
    if not isinstance(runtime, dict):
        raise ValueError('runtime must be a dict')
    copied = deepcopy(runtime)
    if population != 'breast':
        return copied
    messages = research_messages(runtime, case_id, population)
    if len(messages) > 0:
        status = 'requests_ready'
    else:
        status = 'complete'
    copied['research_audit'] = {
        'status': status,
        'provenance': 'missing_input_audit',
        'messages': messages,
    }
    return copied
