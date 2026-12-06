"""Assemble the covalent potency research report."""
import math
import re


ONE_LETTER_TO_THREE = {
    'A': 'ALA',
    'C': 'CYS',
    'D': 'ASP',
    'E': 'GLU',
    'F': 'PHE',
    'G': 'GLY',
    'H': 'HIS',
    'I': 'ILE',
    'K': 'LYS',
    'L': 'LEU',
    'M': 'MET',
    'N': 'ASN',
    'P': 'PRO',
    'Q': 'GLN',
    'R': 'ARG',
    'S': 'SER',
    'T': 'THR',
    'V': 'VAL',
    'W': 'TRP',
    'Y': 'TYR'
}


def _is_clean_string(value):
    if not isinstance(value, str):
        return False
    if value == '':
        return False
    if value != value.strip():
        return False
    return True


def _is_finite_number(value):
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (TypeError, ValueError):
        return False


def build_covalent_report(drug, protein, warhead, site, affinity):
    '''Return the report dict or raise ValueError.

    drug     : {name, smiles}
    protein  : {gene, uniprot, variant{hgvs}, alphagenome}
    warhead  : classify_warhead output
    site     : {contacts, reactive_sites}
    affinity : {status:'predicted', log10_IC50_uM, probability_binary, method, source} or None
    '''
    # Validate drug
    if not isinstance(drug, dict):
        raise ValueError('drug must be a dict')
    if 'name' not in drug or not _is_clean_string(drug['name']):
        raise ValueError('drug name must be a clean non-empty string')
    if 'smiles' not in drug or not _is_clean_string(drug['smiles']):
        raise ValueError('drug smiles must be a clean non-empty string')

    # Validate protein
    if not isinstance(protein, dict):
        raise ValueError('protein must be a dict')
    if 'gene' not in protein or not _is_clean_string(protein['gene']):
        raise ValueError('protein gene must be a clean non-empty string')
    if 'uniprot' not in protein or not _is_clean_string(protein['uniprot']):
        raise ValueError('protein uniprot must be a clean non-empty string')
    if 'variant' not in protein or not isinstance(protein['variant'], dict):
        raise ValueError('protein variant must be a dict')
    if 'hgvs' not in protein['variant'] or not _is_clean_string(protein['variant']['hgvs']):
        raise ValueError('protein variant hgvs must be a clean non-empty string')
    if 'alternate' not in protein['variant'] or not _is_clean_string(protein['variant']['alternate']) or len(protein['variant']['alternate']) != 1 or protein['variant']['alternate'] not in ONE_LETTER_TO_THREE:
        raise ValueError('protein variant alternate must be a clean single uppercase standard one-letter code')
    if 'alphagenome' in protein and protein['alphagenome'] is not None:
        if not isinstance(protein['alphagenome'], dict):
            raise ValueError('protein alphagenome must be a dict or None')

    # Validate warhead (only status, warhead, tier; no rejected validation)
    if not isinstance(warhead, dict):
        raise ValueError('warhead must be a dict')
    if 'status' not in warhead or warhead['status'] not in ('classified', 'unclassified'):
        raise ValueError('warhead status must be classified or unclassified')
    if warhead['status'] == 'classified':
        if 'warhead' not in warhead or not _is_clean_string(warhead['warhead']):
            raise ValueError('warhead.warhead must be a clean non-empty string')
        if 'tier' not in warhead or not isinstance(warhead['tier'], int) or isinstance(warhead['tier'], bool) or warhead['tier'] not in (1, 2, 3):
            raise ValueError('warhead.tier must be an int in {1,2,3}')
    else:
        if 'warhead' not in warhead or warhead['warhead'] is not None:
            raise ValueError('warhead.warhead must be None when unclassified')
        if 'tier' not in warhead or warhead['tier'] is not None:
            raise ValueError('warhead.tier must be None when unclassified')

    # Validate site
    if not isinstance(site, dict):
        raise ValueError('site must be a dict')
    if 'contacts' not in site or not isinstance(site['contacts'], list):
        raise ValueError('site.contacts must be a list')
    if 'reactive_sites' not in site or not isinstance(site['reactive_sites'], list):
        raise ValueError('site.reactive_sites must be a list')

    # Determine variant site contacted based on protein variant position and contacts
    variant_site_contacted = False
    variant_site = None
    if 'position' in protein['variant'] and protein['variant']['position'] is not None:
        target_position = protein['variant']['position']
        for contact in site['contacts']:
            if isinstance(contact, dict) and 'residue' in contact and contact['residue'] == target_position:
                variant_site_contacted = True
                variant_site = contact.copy()
                break

    # Compute variant residue match and reactive status
    variant_residue_match = False
    variant_site_reactive = False
    if variant_site is not None:
        amino_acid = variant_site.get('amino_acid')
        if amino_acid == ONE_LETTER_TO_THREE[protein['variant']['alternate']]:
            variant_residue_match = True
        if amino_acid in ('CYS', 'HIS', 'LYS'):
            variant_site_reactive = True

    # Validate affinity
    if affinity is not None:
        if not isinstance(affinity, dict):
            raise ValueError('affinity must be a dict or None')
        if affinity.get('status') != 'predicted':
            raise ValueError('affinity.status must be predicted')
        if not _is_finite_number(affinity.get('log10_IC50_uM')):
            raise ValueError('affinity.log10_IC50_uM must be a finite int or float')
        prob = affinity.get('probability_binary')
        if prob is not None:
            if not _is_finite_number(prob):
                raise ValueError('affinity.probability_binary must be None or a finite number')
            if not (0 <= prob <= 1):
                raise ValueError('affinity.probability_binary must be between 0 and 1')
        if not _is_clean_string(affinity.get('method')):
            raise ValueError('affinity.method must be a clean non-empty string')
        if not _is_clean_string(affinity.get('source')):
            raise ValueError('affinity.source must be a clean non-empty string')

    # Build output in exact key order
    report = {}
    report['schema'] = 'onkorag.covalent_potency.v1'
    report['gene'] = protein['gene']
    report['uniprot'] = protein['uniprot']
    report['drug'] = drug.copy()
    report['variant'] = protein['variant'].copy()
    if 'alphagenome' in protein and isinstance(protein['alphagenome'], dict):
        report['alphagenome'] = protein['alphagenome'].copy()
    else:
        report['alphagenome'] = None
    report['warhead'] = warhead.copy()
    report['covalent_site'] = {
        'contacts': len(site['contacts']),
        'reactive_sites': site['reactive_sites'].copy(),
        'reactive_residue_present': bool(site['reactive_sites']),
        'variant_site_contacted': variant_site_contacted,
        'variant_site': variant_site,
        'variant_residue_match': variant_residue_match,
        'variant_site_reactive': variant_site_reactive
    }

    if affinity is not None:
        binding_affinity = affinity.copy()
        binding_affinity['status'] = 'predicted_non_covalent'
        report['binding_affinity'] = binding_affinity
    else:
        report['binding_affinity'] = {
            'status': 'not_computed',
            'reason': 'No predicted affinity is available.'
        }

    if affinity is None or warhead['status'] != 'classified':
        missing_parts = []
        if affinity is None:
            missing_parts.append('affinity')
        if warhead['status'] != 'classified':
            missing_parts.append('warhead')
        reason = ' and '.join(missing_parts)
        report['covalent_potency'] = {
            'status': 'not_computable',
            'reason': reason
        }
    elif variant_site is not None and not variant_residue_match:
        report['covalent_potency'] = {
            'status': 'not_computable',
            'reason': 'Structure residue at the variant site does not match the patient alternate; fold the mutant.'
        }
    else:
        recognition = -affinity['log10_IC50_uM']
        tier = warhead['tier']
        site_contact = 1.0 if (variant_residue_match and variant_site_reactive) else 0.0
        index = recognition + 0.5 * tier + 0.5 * site_contact
        report['covalent_potency'] = {
            'status': 'index_only',
            'index': index,
            'components': {
                'recognition': recognition,
                'reactivity_tier': tier,
                'site_contact': site_contact
            },
            'formula': 'recognition + 0.5*reactivity_tier + 0.5*site_contact',
            'scope': 'explicit_toy_assumption; not an affinity, dose or clinical claim'
        }

    report['clinical_release'] = False
    report['patient_specific'] = False

    return report
