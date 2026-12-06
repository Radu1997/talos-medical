"""Read a Boltz-produced mmCIF using gemmi; scores are model confidence, not coverage."""

import math
from pathlib import Path


def read_boltz_cif(path, *, antibody=False):
    try:
        import gemmi
    except ImportError as exc:
        raise RuntimeError('gemmi is required to read Boltz structures') from exc
    path = Path(path)
    if path.stat().st_size > 12000000:
        raise ValueError('Structure too large')
    structure = gemmi.read_structure(str(path))
    backbone = []
    ligand = []
    if len(structure) == 0:
        raise ValueError('No model in structure')
    for chain in structure[0]:
        for residue in chain:
            is_protein = gemmi.find_tabulated_residue(residue.name).is_amino_acid()
            for atom in residue:
                xyz = [atom.pos.x, atom.pos.y, atom.pos.z]
                if not all(math.isfinite(x) for x in xyz):
                    continue
                if antibody and is_protein and chain.name in ('B', 'C'):
                    ligand.append(
                        {
                            'xyz': xyz,
                            'atom': atom.name,
                            'chain': chain.name,
                            'residue': str(residue.seqid.num),
                        }
                    )
                elif is_protein and atom.name.strip() == 'CA':
                    score = float(atom.b_iso)
                    backbone.append(
                        {
                            'xyz': xyz,
                            'chain': chain.name,
                            'residue': residue.seqid.num,
                            'amino_acid': residue.name,
                            'insertion_code': str(residue.seqid.icode).strip(),
                            'plddt': score if math.isfinite(score) and 0 <= score <= 100 else None,
                        }
                    )
                elif not is_protein:
                    ligand.append(
                        {
                            'xyz': xyz,
                            'atom': atom.name,
                            'chain': chain.name,
                            'residue': str(residue.seqid.num),
                        }
                    )
    if not backbone:
        raise ValueError('No alpha-carbon coordinates')
    return {
        'backbone': backbone,
        'ligand_atoms': ligand,
        'interpretation': 'Boltz predicted structure; B-factor values are model confidence, not calibrated probability or proven binding.',
        'source': 'https://api.boltz.bio/docs/api/guides/predictions/',
    }
