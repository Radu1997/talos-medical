"""Geometric feasibility of a covalent adduct pose (not a docking engine).

Checks whether the nearest ligand atom can reach the nucleophile side chain and
whether the straight path is blocked by other protein atoms. Returns a declared
feasibility status, never a binding energy.
"""
from onkorag.core.numbers import positive_number as _finite_positive
import math

NUCLEOPHILE_ATOMS = {"CYS": "SG", "HIS": "NE2", "LYS": "NZ"}
CLEARANCE_RADIUS = 1.2


def _distance(left, right):
    return math.sqrt(
        (left["x"] - right["x"]) ** 2
        + (left["y"] - right["y"]) ** 2
        + (left["z"] - right["z"]) ** 2
    )


def _segment_distance(point, start, end):
    dx, dy, dz = end["x"] - start["x"], end["y"] - start["y"], end["z"] - start["z"]
    length_sq = dx * dx + dy * dy + dz * dz
    if length_sq == 0:
        return _distance(point, start)
    t = ((point["x"] - start["x"]) * dx + (point["y"] - start["y"]) * dy + (point["z"] - start["z"]) * dz) / length_sq
    t = max(0.0, min(1.0, t))
    projection = {"x": start["x"] + t * dx, "y": start["y"] + t * dy, "z": start["z"] + t * dz}
    return _distance(point, projection)


def pose_feasibility(atoms, ligand_chain, residue, amino_acid, cutoff=5.0):
    """Return {status, distance_A, nucleophile, ligand_atom, blocking_atoms}."""
    if not isinstance(atoms, list) or not atoms:
        raise ValueError("atoms must be a non-empty list")
    if not isinstance(ligand_chain, str) or ligand_chain.strip() == "":
        raise ValueError("ligand_chain must be a non-empty string")
    if isinstance(residue, bool) or not isinstance(residue, int) or residue <= 0:
        raise ValueError("residue must be a positive integer")
    if amino_acid not in NUCLEOPHILE_ATOMS:
        raise ValueError("amino_acid must be one of CYS, HIS, LYS")
    cutoff = _finite_positive(cutoff, "cutoff")

    atom_name = NUCLEOPHILE_ATOMS[amino_acid]
    nucleophile = None
    for atom in atoms:
        if (atom.get("group") == "ATOM" and atom.get("residue") == residue
                and atom.get("comp_id") == amino_acid and atom.get("atom_name") == atom_name):
            nucleophile = atom
            break
    if nucleophile is None:
        return {"status": "nucleophile_missing", "distance_A": None,
                "nucleophile": None, "ligand_atom": None, "blocking_atoms": []}

    ligand_atoms = [atom for atom in atoms
                    if atom.get("group") == "HETATM" and atom.get("chain") == ligand_chain]
    if not ligand_atoms:
        return {"status": "ligand_missing", "distance_A": None,
                "nucleophile": nucleophile, "ligand_atom": None, "blocking_atoms": []}

    nearest = min(ligand_atoms, key=lambda atom: _distance(atom, nucleophile))
    distance = _distance(nearest, nucleophile)

    blocking = []
    for atom in atoms:
        if atom.get("group") != "ATOM":
            continue
        if atom is nucleophile or (atom.get("residue") == residue and atom.get("chain") == nucleophile.get("chain")):
            continue
        clearance = _segment_distance(atom, nearest, nucleophile)
        if clearance <= CLEARANCE_RADIUS:
            blocking.append({
                "chain": atom.get("chain"),
                "residue": atom.get("residue"),
                "atom_name": atom.get("atom_name"),
                "clearance_A": clearance,
            })
    blocking = sorted(blocking, key=lambda row: (row["clearance_A"], row["chain"], row["residue"]))[:5]

    if blocking:
        status = "blocked"
    elif distance <= cutoff:
        status = "feasible"
    else:
        status = "too_far"
    return {
        "status": status,
        "distance_A": distance,
        "nucleophile": {"chain": nucleophile.get("chain"), "residue": residue,
                        "amino_acid": amino_acid, "atom_name": atom_name},
        "ligand_atom": {"atom_name": nearest.get("atom_name"), "comp_id": nearest.get("comp_id")},
        "blocking_atoms": blocking,
        "cutoff_A": cutoff,
        "scope": "geometric feasibility only; not docking and not an energy",
    }
