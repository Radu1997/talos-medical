"""Deterministic splits for covalent data by warhead class and Murcko scaffold."""
import hashlib

from rdkit import Chem
from rdkit.Chem.Scaffolds import MurckoScaffold


def _import_rdkit():
    return Chem, MurckoScaffold


def scaffold_key(smiles):
    if not isinstance(smiles, str) or smiles.strip() == "" or smiles.strip() != smiles:
        raise ValueError("smiles must be a clean non-empty string")
    Chem, MurckoScaffold = _import_rdkit()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError("invalid SMILES")
    scaffold = MurckoScaffold.MurckoScaffoldSmiles(mol=mol)
    return scaffold or smiles


def assign_splits(records):
    """Return records copied with a deterministic 'split' field."""
    if not isinstance(records, list) or not records:
        raise ValueError("records must be a non-empty list")
    assigned = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("each record must be a dict")
        warhead = record.get("warhead")
        if not isinstance(warhead, str) or not warhead.strip():
            raise ValueError("warhead must be a non-empty string")
        key = warhead + "|" + scaffold_key(record.get("smiles"))
        bucket = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) % 10
        split = "train" if bucket < 6 else ("validation" if bucket < 8 else "test")
        assigned.append({**record, "scaffold": scaffold_key(record.get("smiles")), "split": split})
    return assigned
