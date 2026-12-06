"""Rule-based drug modifications and covalent/physicochemical deltas.

Enumerates chemically valid edits (for example fluorination) with RDKit and
reports declared proxy deltas. It never claims improved binding: the output is a
research hypothesis ranked by a transparent heuristic, not a prediction.
"""
import math

from rdkit import Chem
from rdkit.Chem import Descriptors, rdMolDescriptors

from onkorag.integrations.warhead import WARHEADS, classify_warhead

MODEL = "drug-modifications-v1"
OPERATIONS = ("alkene_fluorination", "aromatic_fluorination", "aromatic_chlorination",
              "aromatic_methylation", "aromatic_hydroxylation")
EWG_PATTERNS = ("[F]", "[Cl]", "[Br]", "[NX1]#[CX2]", "[N+](=O)[O-]", "C(F)(F)F")


def _mol(smiles):
    if not isinstance(smiles, str) or smiles.strip() == "" or smiles.strip() != smiles:
        raise ValueError("smiles must be a clean non-empty string")
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError("invalid SMILES")
    return mol


def _canonical(mol):
    try:
        Chem.SanitizeMol(mol)
        return Chem.MolToSmiles(mol)
    except Exception:
        return None


def _add_atom(mol, index, atomic_number):
    rw = Chem.RWMol(mol)
    new_index = rw.AddAtom(Chem.Atom(atomic_number))
    rw.AddBond(index, new_index, Chem.BondType.SINGLE)
    return _canonical(rw.GetMol())


def enumerate_modifications(smiles, limit=8):
    """Return valid, unique modified SMILES grouped by operation."""
    mol = _mol(smiles)
    products = {}
    alkene = Chem.MolFromSmarts("[CH]=[CH2]")
    for match in mol.GetSubstructMatches(alkene):
        for index in match:
            atom = mol.GetAtomWithIdx(index)
            if atom.GetTotalNumHs() == 0:
                continue
            candidate = _add_atom(mol, index, 9)
            if candidate and candidate != Chem.MolToSmiles(mol):
                products.setdefault("alkene_fluorination", set()).add(candidate)
    for operation, atomic_number in (("aromatic_fluorination", 9), ("aromatic_chlorination", 17),
                                     ("aromatic_methylation", 6), ("aromatic_hydroxylation", 8)):
        count = 0
        for atom in mol.GetAtoms():
            if count >= limit:
                break
            if not atom.GetIsAromatic() or atom.GetTotalNumHs() == 0:
                continue
            if operation == "aromatic_methylation":
                rw = Chem.RWMol(mol)
                carbon = rw.AddAtom(Chem.Atom(6))
                rw.AddBond(atom.GetIdx(), carbon, Chem.BondType.SINGLE)
                candidate = _canonical(rw.GetMol())
            else:
                candidate = _add_atom(mol, atom.GetIdx(), atomic_number)
            if candidate and candidate != Chem.MolToSmiles(mol):
                products.setdefault(operation, set()).add(candidate)
                count += 1
    output = []
    for operation in OPERATIONS:
        for candidate in sorted(products.get(operation, ()))[:limit]:
            output.append({"operation": operation, "smiles": candidate})
    return output


def properties(smiles):
    mol = _mol(smiles)
    return {
        "mw": Descriptors.MolWt(mol),
        "logp": Descriptors.MolLogP(mol),
        "tpsa": rdMolDescriptors.CalcTPSA(mol),
        "hbd": rdMolDescriptors.CalcNumHBD(mol),
        "hba": rdMolDescriptors.CalcNumHBA(mol),
        "rotatable": rdMolDescriptors.CalcNumRotatableBonds(mol),
    }


def _ewg_count(mol, warhead_smarts):
    pattern = Chem.MolFromSmarts(warhead_smarts)
    if pattern is None:
        return 0
    matches = mol.GetSubstructMatches(pattern)
    atoms = {index for match in matches for index in match}
    count = 0
    for index in atoms:
        atom = mol.GetAtomWithIdx(index)
        for neighbour in atom.GetNeighbors():
            if neighbour.GetIdx() in atoms:
                continue
            symbol = neighbour.GetSymbol()
            if symbol in ("F", "Cl", "Br"):
                count += 1
            elif symbol == "N" and neighbour.GetTotalNumHs() == 0 and any(
                    bond.GetBondType() == Chem.BondType.TRIPLE for bond in neighbour.GetBonds()):
                count += 1
            elif symbol == "C" and sum(1 for bond in neighbour.GetBonds()
                                       if bond.GetOtherAtom(neighbour).GetSymbol() == "F") >= 2:
                count += 1
    return count


def warhead_reactivity(smiles):
    """Warhead-local heuristic: tier + 0.5 * nearby electron-withdrawing groups."""
    mol = _mol(smiles)
    classified = classify_warhead(smiles)
    if classified["status"] != "classified":
        return {"status": "unclassified", "score": None, "tier": None, "ewg_count": None}
    smarts = next(item[1] for item in WARHEADS if item[0] == classified["warhead"])
    ewg = _ewg_count(mol, smarts)
    score = float(classified["tier"]) + 0.5 * min(3, ewg)
    return {"status": "heuristic", "score": score, "tier": classified["tier"],
            "ewg_count": ewg, "warhead": classified["warhead"], "model": MODEL,
            "scope": "explicit_toy_assumption; not a measured rate or binding claim"}


def _violations(props):
    count = 0
    if props["mw"] > 500:
        count += 1
    if props["logp"] < 0 or props["logp"] > 5:
        count += 1
    if props["tpsa"] > 140:
        count += 1
    if props["hbd"] > 5:
        count += 1
    if props["rotatable"] > 10:
        count += 1
    return count


def evaluate_modifications(smiles):
    """Return candidates with declared deltas and a transparent ranking."""
    base_props = properties(smiles)
    base_reactivity = warhead_reactivity(smiles)
    base_violations = _violations(base_props)
    rows = []
    for item in enumerate_modifications(smiles):
        props = properties(item["smiles"])
        reactivity = warhead_reactivity(item["smiles"])
        if reactivity["status"] != "heuristic":
            continue
        rows.append({
            "operation": item["operation"],
            "smiles": item["smiles"],
            "reactivity": reactivity,
            "properties": props,
            "delta": {
                "reactivity": reactivity["score"] - base_reactivity["score"],
                "mw": props["mw"] - base_props["mw"],
                "logp": props["logp"] - base_props["logp"],
                "tpsa": props["tpsa"] - base_props["tpsa"],
                "violations": _violations(props) - base_violations,
            },
            "improves_covalent_proxy": reactivity["score"] > base_reactivity["score"],
            "physchem_ok": _violations(props) <= base_violations,
        })
    rows.sort(key=lambda row: (-row["reactivity"]["score"], _violations(row["properties"]),
                               row["properties"]["mw"], row["operation"], row["smiles"]))
    return {
        "model": MODEL,
        "base": {"smiles": smiles, "reactivity": base_reactivity,
                 "properties": base_props, "violations": base_violations},
        "candidates": rows,
        "scope": "explicit_toy_assumption; modifications are hypotheses, not synthesized or measured",
    }


def evaluate_physchem_modifications(smiles):
    """Physicochemical-only evaluation for drugs without a covalent warhead."""
    base_props = properties(smiles)
    base_violations = _violations(base_props)
    rows = []
    for item in enumerate_modifications(smiles):
        props = properties(item["smiles"])
        violations = _violations(props)
        rows.append({
            "operation": item["operation"],
            "smiles": item["smiles"],
            "properties": props,
            "delta": {
                "mw": props["mw"] - base_props["mw"],
                "logp": props["logp"] - base_props["logp"],
                "tpsa": props["tpsa"] - base_props["tpsa"],
                "violations": violations - base_violations,
            },
            "physchem_ok": violations <= base_violations,
            "closer_to_mid_logp": abs(props["logp"] - 2.5) < abs(base_props["logp"] - 2.5),
        })
    rows.sort(key=lambda row: (row["delta"]["violations"], abs(row["properties"]["logp"] - 2.5),
                               row["properties"]["mw"], row["operation"]))
    return {
        "model": MODEL,
        "mode": "physchem_only",
        "base": {"smiles": smiles, "properties": base_props, "violations": base_violations},
        "candidates": rows,
        "scope": "explicit_toy_assumption; physicochemical proxies only, no covalent warhead",
    }
