"""Package interaction evidence for the drug interaction specialist."""
import hashlib
import json
import math
import re
from datetime import date

BINDING_STATUSES = ('computed', 'not_computed', 'unavailable', 'measured')
CONTEXT_FIELDS = ('case_id', 'target_id', 'drug_id', 'decision_date', 'input_hash')
STRUCTURE_KINDS = ('reference', 'mutant_prediction', 'experimental')
AMINO_ACIDS = 'ACDEFGHIKLMNPQRSTVWY'


def _is_clean_string(value):
    return isinstance(value, str) and value != '' and value.strip() == value


def _is_iso_date(value):
    if not _is_clean_string(value):
        return False
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value) is None:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_hash(value):
    if not _is_clean_string(value):
        return False
    return re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _is_finite_number(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return value == value and value != float('inf') and value != float('-inf')
    return False


def _require_dict(value, name):
    if not isinstance(value, dict):
        raise ValueError(name + ' must be a dict')
    return value


def _validate_context_fields(context):
    _require_dict(context, 'context')
    if len(context) != len(CONTEXT_FIELDS):
        raise ValueError('context must contain exactly the required five fields')
    for field in CONTEXT_FIELDS:
        if field not in context:
            raise ValueError('context is missing field: ' + field)
        if not _is_clean_string(context[field]):
            raise ValueError('context field must be a clean non-empty string: ' + field)
    if not _is_iso_date(context['decision_date']):
        raise ValueError('context decision_date must be a valid YYYY-MM-DD date')
    if not _is_hash(context['input_hash']):
        raise ValueError('context input_hash must be a 64-character hex hash')
    return context


def _is_clean_protein_sequence(value):
    if not isinstance(value, str) or value == '':
        return False
    for character in value:
        if character not in AMINO_ACIDS:
            return False
    return True


def _validate_structure(structure):
    _require_dict(structure, 'structure')
    if structure.get('population') != 'breast':
        raise ValueError('structure population must be breast')
    if not _is_clean_string(structure.get('provenance')):
        raise ValueError('structure provenance must be a clean non-empty string')
    if structure.get('structure_kind') not in STRUCTURE_KINDS:
        raise ValueError('structure structure_kind must be one of reference, mutant_prediction, experimental')
    if not _is_clean_protein_sequence(structure.get('protein_sequence')):
        raise ValueError('structure protein_sequence must be a non-empty uppercase sequence drawn from ACDEFGHIKLMNPQRSTVWY')
    residue_map = structure.get('residue_map')
    if not isinstance(residue_map, list) or len(residue_map) == 0:
        raise ValueError('structure residue_map must be a non-empty list')
    if not _is_hash(structure.get('structure_sha256')):
        raise ValueError('structure structure_sha256 must be a 64-character hex hash')
    if not isinstance(structure.get('uncertainty'), dict):
        raise ValueError('structure uncertainty must be a dict')
    return structure


def _validate_study(study):
    _require_dict(study, 'study')
    if study.get('population') != 'breast':
        raise ValueError('study population must be breast')
    if not _is_clean_string(study.get('hypothesis')):
        raise ValueError('study hypothesis must be a clean non-empty string')
    return study


def _validate_ligand(ligand):
    _require_dict(ligand, 'ligand')
    if not _is_clean_string(ligand.get('name')):
        raise ValueError('ligand name must be a clean non-empty string')
    smiles = ligand.get('smiles')
    if not _is_clean_string(smiles):
        raise ValueError('ligand smiles must be a clean non-empty string')
    if len(smiles) > 1000:
        raise ValueError('ligand smiles must be at most 1000 characters')
    if re.search(r'\s', smiles) is not None:
        raise ValueError('ligand smiles must contain no whitespace')
    if not _is_clean_string(ligand.get('source')):
        raise ValueError('ligand source must be a clean non-empty string')
    return ligand


def _validate_binding(binding):
    _require_dict(binding, 'binding')
    status = binding.get('status')
    if status not in BINDING_STATUSES:
        raise ValueError('binding status must be one of computed, not_computed, unavailable')
    if status != 'measured':
        if not _is_clean_string(binding.get('reason')):
            raise ValueError('binding reason must be a clean non-empty string')
        if not _is_clean_string(binding.get('method')):
            raise ValueError('binding method must be a clean non-empty string')
    value = binding.get('value')
    units = binding.get('units')
    if status == 'computed':
        if not _is_finite_number(value):
            raise ValueError('binding value must be a finite int or float when status is computed')
        if not _is_clean_string(units):
            raise ValueError('binding units must be a clean non-empty string when status is computed')
    elif status == 'measured':
        if not _is_finite_number(value) or value <= 0:
            raise ValueError('binding value must be a finite int or float greater than zero when status is measured')
        if not _is_clean_string(units):
            raise ValueError('binding units must be a clean non-empty string when status is measured')
        if binding.get('type') not in ('IC50', 'Ki', 'Kd'):
            raise ValueError('binding type must be one of IC50, Ki, Kd when status is measured')
        if binding.get('relation') != '=':
            raise ValueError('binding relation must be exactly "=" when status is measured')
        for measured_field in ('assay_chembl_id', 'source_url', 'pdb_id', 'ligand_code', 'provenance'):
            if not _is_clean_string(binding.get(measured_field)):
                raise ValueError('binding ' + measured_field + ' must be a clean non-empty string when status is measured')
        source_url = binding.get('source_url')
        if not source_url.startswith('https://'):
            raise ValueError('binding source_url must start with https:// when status is measured')
        for boolean_field in ('variant_matched', 'case_specific', 'variant_in_model'):
            field_value = binding.get(boolean_field)
            if field_value is not True and field_value is not False:
                raise ValueError('binding ' + boolean_field + ' must be exactly True or False when status is measured')
        activity_id = binding.get('activity_id')
        if isinstance(activity_id, bool):
            raise ValueError('binding activity_id must be an int or non-empty string when status is measured')
        if not isinstance(activity_id, int) and not _is_clean_string(activity_id):
            raise ValueError('binding activity_id must be an int or non-empty string when status is measured')
    else:
        if value is not None:
            raise ValueError('binding value must be None when status is not computed or measured')
        if units is None:
            units = 'log10_IC50'
        elif not _is_clean_string(units):
            raise ValueError('binding units must be a clean non-empty string when provided')
    return status, value, units


def _validate_prediction(prediction):
    if prediction is None:
        return None
    if not isinstance(prediction, dict):
        raise ValueError('prediction must be a dict when provided')
    if prediction.get('status') != 'computed':
        raise ValueError('prediction status must be exactly computed')
    if not _is_finite_number(prediction.get('predicted_log10_IC50_uM')):
        raise ValueError('prediction predicted_log10_IC50_uM must be a finite int or float')
    affinity_probability_binary = prediction.get('affinity_probability_binary')
    if affinity_probability_binary is not None:
        if not _is_finite_number(affinity_probability_binary):
            raise ValueError('prediction affinity_probability_binary must be None or a finite int or float')
        if affinity_probability_binary < 0 or affinity_probability_binary > 1:
            raise ValueError('prediction affinity_probability_binary must be between 0 and 1 inclusive')
    for field in ('model', 'source'):
        if not _is_clean_string(prediction.get(field)):
            raise ValueError('prediction ' + field + ' must be a clean non-empty string')
    for field in ('input_sha256', 'sequence_sha256'):
        if not _is_hash(prediction.get(field)):
            raise ValueError('prediction ' + field + ' must be a 64-character hex hash')
    if prediction.get('msa') not in ('empty', 'server'):
        raise ValueError('prediction msa must be exactly empty')
    return prediction


def _measured_log10_uM(binding):
    value = binding['value']
    units = binding['units']
    units_lower = units.casefold()
    if units_lower == 'nm':
        factor = 1
    elif units_lower == 'um':
        factor = 1000
    elif units_lower == 'm':
        factor = 1000000000
    else:
        raise ValueError('binding units must be nM, uM, or M for prediction comparison')
    value_nM = value * factor
    return math.log10(value_nM / 1000)


def build_interaction_artifact(structure, study, ligand, binding, prediction=None):
    '''Return an interaction payload or raise ValueError.

    structure : payload produced by build_structure_artifact
    study     : payload produced by build_study_artifact
    ligand    : {name, smiles, source}
    binding   : {status, reason, method} (status must be in BINDING_STATUSES)
    '''
    _validate_structure(structure)
    _validate_study(study)
    _validate_ligand(ligand)
    binding_status, binding_value, binding_units = _validate_binding(binding)
    validated_prediction = _validate_prediction(prediction)

    context = _validate_context_fields(structure.get('context'))
    study_context = _validate_context_fields(study.get('context'))
    for field in CONTEXT_FIELDS:
        if context[field] != study_context[field]:
            raise ValueError('structure and study decision contexts must be identical')

    evidence_refs = []
    raw_refs = structure.get('evidence_refs')
    if isinstance(raw_refs, list):
        evidence_refs = sorted(raw_refs)

    structure_confidence = {}
    structure_uncertainty = structure.get('uncertainty')
    if isinstance(structure_uncertainty, dict):
        raw_confidence = structure_uncertainty.get('structure_confidence')
        if isinstance(raw_confidence, dict):
            structure_confidence = raw_confidence.copy()

    interpretation = 'Research hypothesis only; affinity and exposure are separate endpoints; no binding, safety or benefit is established.'

    if binding_status == 'measured':
        endpoint_binding = 'measured' if binding['case_specific'] is True else 'measured_reference'
        affinity = {
            'status': binding_status,
            'value': binding_value,
            'units': binding_units,
            'type': binding['type'],
            'relation': binding['relation'],
            'assay_chembl_id': binding['assay_chembl_id'],
            'source_url': binding['source_url'],
            'pdb_id': binding['pdb_id'],
            'ligand_code': binding['ligand_code'],
            'variant_matched': binding['variant_matched'],
            'case_specific': binding['case_specific'],
            'method': 'reference_measurement',
            'reason': 'Measured study reference; not a prediction from this pipeline.',
        }
    else:
        endpoint_binding = binding_status
        affinity = {
            'status': binding_status,
            'value': binding_value,
            'units': binding_units,
            'method': binding['method'],
            'reason': binding['reason'],
        }

    result = {
        'population': 'breast',
        'provenance': 'interaction:' + structure['structure_sha256'] + '|' + context['case_id'],
        'context': context.copy(),
        'case_id': context['case_id'],
        'evidence_refs': evidence_refs,
        'target_id': context['target_id'],
        'ligand_name': ligand['name'],
        'ligand_smiles': ligand['smiles'],
        'ligand_source': ligand['source'],
        'structure_id': structure['structure_sha256'],
        'affinity': affinity,
        'exposure': {
            'status': 'not_computed',
            'value': None,
            'units': 'AUC',
            'reason': 'No validated population PK or PBPK model is configured; exposure cannot be derived from binding.',
        },
        'endpoints': {
            'binding': endpoint_binding,
            'exposure': 'not_computed',
            'toxicity': 'not_assessed',
            'benefit': 'not_established',
        },
        'uncertainty': {
            'calibration': 'uncalibrated',
            'affinity': endpoint_binding,
            'exposure': 'not_computed',
            'structure_confidence': structure_confidence,
        },
        'evidence_level': 'hypothesis',
        'patient_specific': False,
        'clinical_release': False,
        'interpretation': interpretation,
    }

    if validated_prediction is None:
        result['prediction'] = None
        result['comparison'] = {
            'status': 'not_comparable',
            'reason': 'No Boltz prediction is available for this case.'
        }
        result['endpoints']['predicted_binding'] = 'not_computed'
        result['uncertainty']['predicted_affinity'] = None
    else:
        prediction_copy = validated_prediction.copy()
        result['prediction'] = prediction_copy
        result['endpoints']['predicted_binding'] = 'computed'
        result['uncertainty']['predicted_affinity'] = 'uncalibrated_model_output'
        if binding_status == 'measured':
            measured_log10_uM = _measured_log10_uM(binding)
            delta_log10 = validated_prediction['predicted_log10_IC50_uM'] - measured_log10_uM
            result['comparison'] = {
                'status': 'compared',
                'delta_log10': delta_log10,
                'abs_delta_log10': abs(delta_log10),
                'units': 'log10_IC50_uM',
                'note': 'Single-case research comparison; no accuracy or clinical claim.'
            }
        else:
            result['comparison'] = {
                'status': 'not_comparable',
                'reason': 'No measured affinity is available for comparison.'
            }

    return result
