"""Generate and triage small-molecule analogs.

This is a hypothesis-generation module, not a binding predictor. It enumerates
simple transformations (fluorination, methylation, hydroxylation) and reports
property-based triage and structural-alert toxicity. Binding must be measured or
modelled separately.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from rdkit import Chem
from rdkit.Chem import Crippen, Descriptors, Lipinski, QED, rdMolDescriptors
from rdkit.Chem.FilterCatalog import FilterCatalog, FilterCatalogParams


def _catalog():
    params = FilterCatalogParams()
    for name in ("PAINS", "BRENK", "NIH"):
        value = getattr(FilterCatalogParams.FilterCatalogs, name, None)
        if value is not None:
            params.AddCatalog(value)
    return FilterCatalog(params)


CATALOG = _catalog()


def _canonical(mol):
    try:
        Chem.SanitizeMol(mol)
        return Chem.MolToSmiles(mol, canonical=True)
    except Exception:
        return None


def _add_atom(mol, atom_index, symbol, hydrogens):
    editable = Chem.RWMol(mol)
    atom = editable.GetAtomWithIdx(atom_index)
    if atom.GetTotalNumHs() < 1:
        return None
    atom.SetNumExplicitHs(atom.GetTotalNumHs() - 1)
    new_index = editable.AddAtom(Chem.Atom(symbol))
    editable.AddBond(atom_index, new_index, Chem.BondType.SINGLE)
    new_atom = editable.GetAtomWithIdx(new_index)
    new_atom.SetNumExplicitHs(hydrogens)
    return _canonical(editable.GetMol())


def enumerate_analogs(parent_smiles, operations=("fluorination", "methylation", "hydroxylation"), limit=24):
    parent = Chem.MolFromSmiles(parent_smiles)
    if parent is None:
        raise ValueError("Invalid parent SMILES")
    parent = Chem.RemoveHs(parent)
    results = []
    for operation in operations:
        for atom in parent.GetAtoms():
            if atom.GetIsAromatic() and atom.GetSymbol() == "C" and atom.GetTotalNumHs() > 0:
                if operation == "fluorination":
                    smiles = _add_atom(parent, atom.GetIdx(), "F", 0)
                elif operation == "hydroxylation":
                    smiles = _add_atom(parent, atom.GetIdx(), "O", 1)
                elif operation == "methylation":
                    smiles = _add_atom(parent, atom.GetIdx(), "C", 3)
                else:
                    smiles = None
                if smiles and smiles != Chem.MolToSmiles(parent, canonical=True):
                    results.append({"operation": operation, "smiles": smiles})
            if len(results) >= limit:
                break
        if len(results) >= limit:
            break
    unique = []
    seen = set()
    for row in results:
        if row["smiles"] not in seen:
            seen.add(row["smiles"])
            unique.append(row)
    return unique[:limit]


def triage(smiles):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError("Invalid candidate SMILES")
    matches = [entry.GetDescription() for entry in CATALOG.GetMatches(mol)]
    mw = float(Descriptors.MolWt(mol))
    logp = float(Crippen.MolLogP(mol))
    tpsa = float(rdMolDescriptors.CalcTPSA(mol))
    hbd = int(Lipinski.NumHDonors(mol))
    hba = int(Lipinski.NumHAcceptors(mol))
    rotatable = int(Lipinski.NumRotatableBonds(mol))
    qed = float(QED.qed(mol))
    property_flags = []
    if mw > 500:
        property_flags.append("MW>500")
    if logp > 5:
        property_flags.append("logP>5")
    if tpsa > 140:
        property_flags.append("TPSA>140")
    if hbd > 5:
        property_flags.append("HBD>5")
    if hba > 10:
        property_flags.append("HBA>10")
    risk = "high" if matches or len(property_flags) >= 3 else "medium" if property_flags else "low"
    return {
        "properties": {"molecular_weight": mw, "logp": logp, "tpsa": tpsa,
                       "hbd": hbd, "hba": hba, "rotatable_bonds": rotatable, "qed": qed},
        "property_flags": property_flags,
        "structural_alerts": matches,
        "toxicity_risk": risk,
        "toxicity_basis": "in_silico_structural_and_property_triage_only",
        "binding": {"status": "not_measured",
                    "note": "no docking or assay; do not claim binding improvement"},
    }


def generate(parent_smiles, operations=("fluorination", "methylation", "hydroxylation"), limit=24):
    candidates = []
    for row in enumerate_analogs(parent_smiles, operations, limit):
        result = triage(row["smiles"])
        result.update({"candidate_id": hashlib.sha256(row["smiles"].encode()).hexdigest()[:16],
                       "parent_smiles": parent_smiles, "operation": row["operation"],
                       "smiles": row["smiles"]})
        result["design_priority"] = (2 if result["toxicity_risk"] == "low" else
                                     1 if result["toxicity_risk"] == "medium" else 0)
        candidates.append(result)
    return sorted(candidates, key=lambda row: (-row["design_priority"], row["candidate_id"]))
