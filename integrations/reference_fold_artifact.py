import math
import re

_STANDARD_AA = {
    'ALA': 'A', 'ARG': 'R', 'ASN': 'N', 'ASP': 'D', 'CYS': 'C',
    'GLN': 'Q', 'GLU': 'E', 'GLY': 'G', 'HIS': 'H', 'ILE': 'I',
    'LEU': 'L', 'LYS': 'K', 'MET': 'M', 'PHE': 'F', 'PRO': 'P',
    'SER': 'S', 'THR': 'T', 'TRP': 'W', 'TYR': 'Y', 'VAL': 'V',
}

_HEX64 = re.compile(r'[0-9a-fA-F]{64}')


def _finite(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def _plddt_band(plddt):
    if plddt >= 90.0:
        return 'very_high'
    if plddt >= 70.0:
        return 'high'
    if plddt >= 50.0:
        return 'low'
    return 'very_low'


def _parse_ca_rows(pdb_text):
    if not isinstance(pdb_text, str):
        raise ValueError('pdb_text must be a string')
    residues = []
    seen = {}
    for line in pdb_text.split('\n'):
        if not line.startswith('ATOM'):
            continue
        if len(line) < 54:
            continue
        atom_name = line[12:16].strip()
        if atom_name != 'CA':
            continue
        alt_loc = line[16:17].strip()
        if alt_loc not in ('', 'A'):
            continue
        chain = line[21:22]
        if chain != 'A':
            continue
        res_name = line[17:20].strip()
        if res_name not in _STANDARD_AA:
            raise ValueError('non-standard residue name: ' + res_name)
        res_seq_text = line[22:26].strip()
        if not re.fullmatch(r'[0-9]+', res_seq_text):
            raise ValueError('invalid residue number')
        res_seq = int(res_seq_text)
        if res_seq in seen:
            raise ValueError('duplicate CA for residue ' + str(res_seq))
        seen[res_seq] = True
        try:
            x = float(line[30:38].strip())
            y = float(line[38:46].strip())
            z = float(line[46:54].strip())
        except (TypeError, ValueError):
            raise ValueError('invalid coordinate')
        if not (_finite(x) and _finite(y) and _finite(z)):
            raise ValueError('non-finite coordinate')
        b_text = line[60:66].strip() if len(line) >= 66 else ''
        if b_text == '':
            raise ValueError('missing pLDDT')
        try:
            plddt = float(b_text)
        except (TypeError, ValueError):
            raise ValueError('invalid pLDDT')
        if not _finite(plddt):
            raise ValueError('non-finite pLDDT')
        if plddt < 0.0 or plddt > 100.0:
            raise ValueError('pLDDT out of range')
        residues.append({
            'residue': res_seq,
            'amino_acid': _STANDARD_AA[res_name],
            'xyz': [x, y, z],
            'plddt': plddt,
        })
    if not residues:
        raise ValueError('no chain A CA atoms found')
    expected = 1
    for entry in residues:
        if entry['residue'] != expected:
            raise ValueError('residue numbering not contiguous from 1')
        expected += 1
    return residues


def _parse_pae(pae_document, n):
    if not isinstance(pae_document, list):
        raise ValueError('pae_document must be a list')
    if len(pae_document) != 1:
        raise ValueError('pae_document must contain exactly one item')
    item = pae_document[0]
    if not isinstance(item, dict):
        raise ValueError('pae item must be a dict')
    if 'predicted_aligned_error' not in item:
        raise ValueError('missing predicted_aligned_error')
    pae = item['predicted_aligned_error']
    if not isinstance(pae, list):
        raise ValueError('predicted_aligned_error must be a list')
    if len(pae) != n:
        raise ValueError('PAE row count mismatch')
    max_pae = item.get('max_predicted_aligned_error')
    if not _finite(max_pae):
        raise ValueError('max_predicted_aligned_error must be finite')
    max_pae = float(max_pae)
    if max_pae <= 0.0:
        raise ValueError('max_predicted_aligned_error must be positive')
    matrix = []
    for row in pae:
        if not isinstance(row, list):
            raise ValueError('PAE row must be a list')
        if len(row) != n:
            raise ValueError('PAE row length mismatch')
        new_row = []
        for value in row:
            if not _finite(value):
                raise ValueError('non-finite PAE value')
            fv = float(value)
            if fv < 0.0 or fv > max_pae:
                raise ValueError('PAE value out of range')
            new_row.append(fv)
        matrix.append(new_row)
    return matrix, max_pae


def _parse_model(model):
    if not isinstance(model, dict):
        raise ValueError('model must be a dict')
    entry_id = model.get('entry_id')
    accession = model.get('accession')
    model_version = model.get('model_version')
    created = model.get('model_created_date')
    structure_source = model.get('structure_source')
    pae_source = model.get('pae_source')
    structure_sha = model.get('structure_sha256')
    pae_sha = model.get('pae_sha256')
    if not isinstance(entry_id, str) or entry_id == '':
        raise ValueError('invalid entry_id')
    if not isinstance(accession, str) or accession == '':
        raise ValueError('invalid accession')
    if isinstance(model_version, bool) or not isinstance(model_version, int):
        raise ValueError('model_version must be an integer')
    if not isinstance(created, str) or created == '':
        raise ValueError('invalid model_created_date')
    if not isinstance(structure_source, str) or not structure_source.startswith('https://'):
        raise ValueError('structure_source must be HTTPS')
    if not isinstance(pae_source, str) or not pae_source.startswith('https://'):
        raise ValueError('pae_source must be HTTPS')
    if not isinstance(structure_sha, str) or _HEX64.fullmatch(structure_sha) is None:
        raise ValueError('invalid structure_sha256')
    if not isinstance(pae_sha, str) or _HEX64.fullmatch(pae_sha) is None:
        raise ValueError('invalid pae_sha256')
    return {
        'entry_id': entry_id,
        'accession': accession,
        'model_version': model_version,
        'model_created_date': created,
        'structure_source': structure_source,
        'pae_source': pae_source,
        'structure_sha256': structure_sha.lower(),
        'pae_sha256': pae_sha.lower(),
    }


def _parse_mutation(mutation, residues):
    if not isinstance(mutation, dict):
        raise ValueError('mutation must be a dict')
    residue = mutation.get('residue')
    if isinstance(residue, bool) or not isinstance(residue, int):
        raise ValueError('mutation residue must be an integer')
    if residue < 1 or residue > len(residues):
        raise ValueError('mutation residue out of range')
    ref = mutation.get('reference_amino_acid')
    alt = mutation.get('alternate_amino_acid')
    label = mutation.get('label')
    if not isinstance(ref, str) or len(ref) != 1 or ref.upper() != ref:
        raise ValueError('invalid reference_amino_acid')
    if not isinstance(alt, str) or len(alt) != 1 or alt.upper() != alt:
        raise ValueError('invalid alternate_amino_acid')
    if ref not in _STANDARD_AA.values():
        raise ValueError('reference_amino_acid not standard')
    if alt not in _STANDARD_AA.values():
        raise ValueError('alternate_amino_acid not standard')
    if ref == alt:
        raise ValueError('reference and alternate must differ')
    if not isinstance(label, str) or label == '':
        raise ValueError('invalid label')
    pdb_aa = residues[residue - 1]['amino_acid']
    if pdb_aa != ref:
        raise ValueError('reference_amino_acid does not match PDB residue')
    return {
        'residue': residue,
        'reference_amino_acid': ref,
        'alternate_amino_acid': alt,
        'label': label,
    }


def build_reference_fold(pdb_text, pae_document, model, mutation):
    residues = _parse_ca_rows(pdb_text)
    n = len(residues)
    pae_matrix, max_pae = _parse_pae(pae_document, n)
    model_info = _parse_model(model)
    mutation_info = _parse_mutation(mutation, residues)

    coordinates = []
    for entry in residues:
        coordinates.append({
            'residue': entry['residue'],
            'amino_acid': entry['amino_acid'],
            'xyz': [entry['xyz'][0], entry['xyz'][1], entry['xyz'][2]],
            'plddt': entry['plddt'],
        })

    heatmap = []
    band_counts = {'very_high': 0, 'high': 0, 'low': 0, 'very_low': 0}
    plddt_sum = 0.0
    for i in range(n):
        row = pae_matrix[i]
        row_sum = 0.0
        row_max = 0.0
        for j in range(n):
            v = row[j]
            row_sum += v
            if v > row_max:
                row_max = v
        mean_pae = row_sum / float(n)
        plddt = residues[i]['plddt']
        band = _plddt_band(plddt)
        band_counts[band] += 1
        plddt_sum += plddt
        heatmap.append({
            'residue': residues[i]['residue'],
            'amino_acid': residues[i]['amino_acid'],
            'plddt': plddt,
            'plddt_band': band,
            'mean_pae': mean_pae,
            'max_pae': row_max,
        })

    mutation_site = None
    for row in heatmap:
        if row['residue'] == mutation_info['residue']:
            mutation_site = {
                'residue': row['residue'],
                'amino_acid': row['amino_acid'],
                'plddt': row['plddt'],
                'plddt_band': row['plddt_band'],
                'mean_pae': row['mean_pae'],
                'max_pae': row['max_pae'],
            }
            break

    mean_plddt = plddt_sum / float(n)
    total = float(n)

    uncertainty = {
        'calibration_status': 'uncalibrated_model_metrics',
        'plddt_interpretation': 'model_confidence_not_probability_of_correctness',
        'pae_interpretation': 'expected_position_error_not_observed_error',
        'residue_heatmap': heatmap,
        'mutation_site': mutation_site,
        'mean_plddt': mean_plddt,
        'fraction_very_high': band_counts['very_high'] / total,
        'fraction_high': band_counts['high'] / total,
        'fraction_low': band_counts['low'] / total,
        'fraction_very_low': band_counts['very_low'] / total,
        'max_predicted_aligned_error': max_pae,
    }

    interpretation = (
        'Versioned canonical reference fold established from validated chain A CA '
        'coordinates and predicted aligned error. These coordinates are not mutant, '
        'not patient-specific, not experimentally confirmed, and do not constitute '
        'binding evidence. The mutation is annotation mapped to reference coordinates '
        'only; no mutant coordinates are produced.'
    )

    return {
        'status': 'reference_fold_established',
        'structure_kind': 'reference_prediction',
        'patient_specific': False,
        'single_fold_claim': False,
        'model': model_info,
        'coordinates': coordinates,
        'mutation_annotation': {
            'status': 'mapped_to_reference_coordinates_only',
            'residue': mutation_info['residue'],
            'reference_amino_acid': mutation_info['reference_amino_acid'],
            'alternate_amino_acid': mutation_info['alternate_amino_acid'],
            'label': mutation_info['label'],
        },
        'uncertainty': uncertainty,
        'interpretation': interpretation,
    }
