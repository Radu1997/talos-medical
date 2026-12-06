"""Covalent chemistry realism: cysteine microenvironment, adduct geometry,
glutathione competition and reversibility.

These are declared heuristics over an existing pose, not a covalent docking
engine, a pKa calculation or a measured reactivity.
"""
from __future__ import annotations

import math

REVERSIBLE_WARHEADS = ("nitrile", "boronic_acid")
GSH_FACTORS = {
    "acrylamide": 0.20,
    "chloroacetamide": 0.08,
    "vinyl_sulfone": 0.05,
    "nitrile": 0.80,
    "boronic_acid": 0.90,
    "none": 1.0,
}
BURIAL_RADIUS = 6.0
HBOND_RADIUS = 3.5
ADDUCT_IDEAL_DISTANCE = 1.8
ADDUCT_MAX_DISTANCE = 2.1


def _distance(left, right):
    return math.sqrt((left["x"] - right["x"]) ** 2 + (left["y"] - right["y"]) ** 2
                     + (left["z"] - right["z"]) ** 2)


def _angle(first, vertex, last):
    left = (first["x"] - vertex["x"], first["y"] - vertex["y"], first["z"] - vertex["z"])
    right = (last["x"] - vertex["x"], last["y"] - vertex["y"], last["z"] - vertex["z"])
    norm_left = math.sqrt(sum(value * value for value in left))
    norm_right = math.sqrt(sum(value * value for value in right))
    if norm_left == 0 or norm_right == 0:
        return 180.0
    cosine = sum(a * b for a, b in zip(left, right)) / (norm_left * norm_right)
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def _nucleophile(atoms, residue, amino_acid="CYS"):
    for atom in atoms:
        if (atom.get("group") == "ATOM" and atom.get("residue") == residue
                and atom.get("comp_id") == amino_acid and atom.get("atom_name") == "SG"):
            return atom
    return None


def cysteine_microenvironment(atoms, residue, chain, amino_acid="CYS"):
    if not isinstance(atoms, list) or not atoms:
        raise ValueError("atoms must be a non-empty list")
    nucleophile = _nucleophile(atoms, residue, amino_acid)
    if nucleophile is None:
        return {"status": "nucleophile_missing"}
    contacts = 0
    donors = 0
    acceptors = 0
    for atom in atoms:
        if atom.get("group") != "ATOM":
            continue
        if atom.get("residue") == residue and atom.get("chain") == chain:
            continue
        distance = _distance(atom, nucleophile)
        if distance <= BURIAL_RADIUS:
            contacts += 1
        if distance <= HBOND_RADIUS and atom.get("element") in ("N", "O"):
            if atom.get("element") == "N":
                donors += 1
            else:
                acceptors += 1
    burial = min(1.0, contacts / 30.0)
    pka = 8.3 - 0.25 * min(4, donors) + 0.3 * burial
    pka = max(5.0, min(11.0, pka))
    if pka <= 7.5:
        nucleophilicity = "high"
    elif pka <= 9.0:
        nucleophilicity = "moderate"
    else:
        nucleophilicity = "low"
    return {
        "status": "heuristic",
        "pka_estimate": pka,
        "nucleophilicity": nucleophilicity,
        "burial": burial,
        "hydrogen_bond_donors": donors,
        "hydrogen_bond_acceptors": acceptors,
        "contacts_within_6A": contacts,
        "scope": "declared_heuristic; not a pKa calculation",
    }


def adduct_geometry(atoms, ligand_chain, residue, amino_acid="CYS"):
    if not isinstance(atoms, list) or not atoms:
        raise ValueError("atoms must be a non-empty list")
    if not isinstance(ligand_chain, str) or ligand_chain.strip() == "":
        raise ValueError("ligand_chain must be a non-empty string")
    nucleophile = _nucleophile(atoms, residue, amino_acid)
    if nucleophile is None:
        return {"status": "nucleophile_missing"}
    ligand = [atom for atom in atoms if atom.get("group") == "HETATM" and atom.get("chain") == ligand_chain]
    carbons = [atom for atom in ligand if atom.get("element") == "C"]
    if not carbons:
        return {"status": "ligand_missing"}
    carbon = min(carbons, key=lambda atom: _distance(atom, nucleophile))
    distance = _distance(carbon, nucleophile)
    neighbours = [atom for atom in ligand
                  if atom is not carbon and _distance(atom, carbon) <= 1.9]
    angle = None
    if neighbours:
        other = min(neighbours, key=lambda atom: _distance(atom, carbon))
        angle = _angle(nucleophile, carbon, other)
    if distance <= ADDUCT_MAX_DISTANCE and angle is not None and 80.0 <= angle <= 135.0:
        status = "feasible"
    elif distance <= 2.6:
        status = "strained"
    else:
        status = "too_far"
    return {
        "status": status,
        "distance_A": distance,
        "approach_angle_deg": angle,
        "ideal_distance_A": ADDUCT_IDEAL_DISTANCE,
        "ligand_carbon": {"atom_name": carbon.get("atom_name"), "comp_id": carbon.get("comp_id")},
        "scope": "geometric heuristic over an existing pose; not covalent docking",
    }


def gsh_competition(warhead, gsh_mM=5.0):
    if not isinstance(warhead, str) or warhead.strip() == "":
        raise ValueError("warhead must be a non-empty string")
    if isinstance(gsh_mM, bool) or not isinstance(gsh_mM, (int, float)) or gsh_mM <= 0:
        raise ValueError("gsh_mM must be positive")
    factor = GSH_FACTORS.get(warhead, 0.2)
    return {
        "status": "declared_heuristic",
        "warhead": warhead,
        "gsh_mM": float(gsh_mM),
        "selectivity_factor": factor,
        "interpretation": "higher factor means less glutathione competition in this declared model",
        "scope": "not a measured glutathione reactivity",
    }


def reversibility(warhead):
    if not isinstance(warhead, str):
        raise ValueError("warhead must be a string")
    return {
        "warhead": warhead,
        "reversible": warhead in REVERSIBLE_WARHEADS,
        "mechanism": "reversible" if warhead in REVERSIBLE_WARHEADS else "irreversible",
        "scope": "class-level rule, not a measured off-rate",
    }


def assess_covalent_realism(atoms, residue, chain, warhead, ligand_chain="B"):
    return {
        "microenvironment": cysteine_microenvironment(atoms, residue, chain),
        "adduct": adduct_geometry(atoms, ligand_chain, residue),
        "glutathione": gsh_competition(warhead),
        "mechanism": reversibility(warhead),
        "scope": "research_only; heuristics over a predicted pose",
    }
