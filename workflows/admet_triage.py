"""In-silico ADMET triage for candidate molecules.

This is not an assay. It reports property-based risk flags and deliberately
keeps binding, permeability, metabolism and clinical toxicity unmeasured.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import Crippen, Descriptors, Lipinski, rdMolDescriptors
from rdkit.Chem.FilterCatalog import FilterCatalog, FilterCatalogParams

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "experiments/admet-triage"


def _catalog():
    params = FilterCatalogParams()
    for name in ("PAINS", "BRENK", "NIH"):
        value = getattr(FilterCatalogParams.FilterCatalogs, name, None)
        if value is not None:
            params.AddCatalog(value)
    return FilterCatalog(params)


CATALOG = _catalog()


def assess(smiles):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError("Invalid SMILES")
    mw = float(Descriptors.MolWt(mol))
    logp = float(Crippen.MolLogP(mol))
    tpsa = float(rdMolDescriptors.CalcTPSA(mol))
    hbd = int(Lipinski.NumHDonors(mol))
    hba = int(Lipinski.NumHAcceptors(mol))
    rot = int(Lipinski.NumRotatableBonds(mol))
    aromatic = sum(1 for atom in mol.GetAtoms() if atom.GetIsAromatic())
    heavy = max(1, int(rdMolDescriptors.CalcNumHeavyAtoms(mol)))
    alerts = [entry.GetDescription() for entry in CATALOG.GetMatches(mol)]
    esol = 0.16 - 0.63 * logp - 0.0062 * mw + 0.066 * rot - 0.74 * (aromatic / heavy)
    flags = []
    if mw > 500:
        flags.append("MW>500")
    if logp > 5:
        flags.append("logP>5")
    if tpsa > 140:
        flags.append("TPSA>140")
    if hbd > 5:
        flags.append("HBD>5")
    if hba > 10:
        flags.append("HBA>10")
    if rot > 10:
        flags.append("rotatable>10")
    if esol < -6:
        flags.append("ESOL<-6")
    risk = "high" if alerts or len(flags) >= 3 else "medium" if flags else "low"
    return {
        "properties": {"molecular_weight": mw, "logp": logp, "tpsa": tpsa,
                       "hbd": hbd, "hba": hba, "rotatable_bonds": rot,
                       "aromatic_atom_fraction": aromatic / heavy,
                       "esol_logS": esol},
        "flags": flags,
        "structural_alerts": alerts,
        "risk": risk,
        "status": "in_silico_triage_only",
        "unmeasured": ["binding", "permeability", "metabolic stability", "hERG assay",
                       "cytotoxicity", "in vivo exposure", "clinical toxicity"],
    }


def main():
    candidates = []
    for path in (ROOT / "experiments/drug-candidates/candidates.json",
                 ROOT / "experiments/target-candidate-library/candidates.json"):
        data = json.loads(path.read_bytes())
        values = data.get("candidates")
        candidates.extend(values if isinstance(values, list) else data.get("rows", []))
    rows = []
    for candidate in candidates:
        result = assess(candidate["smiles"])
        rows.append({"candidate_id": candidate["candidate_id"],
                     "parent_drug": candidate.get("parent_drug"),
                     "patient_target": candidate.get("patient_target"),
                     **result})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "admet.json").write_text(json.dumps(
        {"clinical_release": False, "status": "in_silico_triage_only",
         "candidates": len(rows), "rows": rows,
         "note": "No ADMET assay was run."}, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"candidates": len(rows),
                      "high": sum(row["risk"] == "high" for row in rows),
                      "medium": sum(row["risk"] == "medium" for row in rows),
                      "low": sum(row["risk"] == "low" for row in rows)}, indent=2))


if __name__ == "__main__":
    main()
