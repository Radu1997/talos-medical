'''Classify covalent warheads from a SMILES string using a curated SMARTS table.'''
import re

WARHEADS = [
    ('chloroacetamide', '[Cl,Br,I]CC(=O)[N,O]', 3),
    ('sulfonyl_fluoride', 'S(=O)(=O)F', 3),
    ('vinyl_sulfonamide', 'C=CS(=O)(=O)N', 2),
    ('acrylamide', 'C=CC(=O)N', 2),
    ('epoxide', 'C1OC1', 2),
    ('aziridine', 'C1CN1', 3),
    ('aldehyde', '[CX3H1](=O)[#6]', 2),
    ('boronic_acid', 'B(O)O', 1),
    ('nitrile', '[NX1]#[CX2]', 1),
]


def _import_rdkit():
    try:
        from rdkit import Chem
    except ImportError as exc:
        raise ValueError('RDKit import failed') from exc
    return Chem


def classify_warhead(smiles):
    if not isinstance(smiles, str):
        raise ValueError('SMILES must be a non-empty clean string')
    if smiles == '':
        raise ValueError('SMILES must be a non-empty clean string')
    if smiles != smiles.strip():
        raise ValueError('SMILES must be a non-empty clean string')

    Chem = _import_rdkit()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError('invalid SMILES')

    for name, smarts, tier in WARHEADS:
        pattern = Chem.MolFromSmarts(smarts)
        if pattern is None:
            continue
        if mol.HasSubstructMatch(pattern):
            return {
                'status': 'classified',
                'warhead': name,
                'tier': tier,
                'smarts': smarts,
                'reversible': name in ('nitrile', 'boronic_acid'),
                'conditional': name in ('nitrile', 'boronic_acid'),
            }

    return {
        'status': 'unclassified',
        'warhead': None,
        'tier': None,
        'smarts': None,
        'reversible': False,
        'conditional': False,
    }
