"""Read atom coordinates and summarize contact residues and candidate reactive sites."""
import math

REACTIVE_RESIDUES = ("CYS", "HIS", "LYS")

def _validate_positive_finite(value, name):
    if isinstance(value, bool):
        raise ValueError(name + " must be a finite int or float greater than zero, not bool")
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(name + " must be a finite int or float greater than zero")
    return value

def _sort_key(row):
    return (row["min_distance"], row["chain"], row["residue"])

def parse_atoms(cif_text):
    if not isinstance(cif_text, str) or cif_text == "":
        raise ValueError("cif_text must be a non-empty string")
    atoms = []
    for line in cif_text.split("\n"):
        if not line.startswith("ATOM ") and not line.startswith("HETATM "):
            continue
        parts = line.split()
        if len(parts) < 19:
            continue
        residue_str = parts[6]
        try:
            residue = int(residue_str)
        except (ValueError, TypeError):
            residue = None
        try:
            x = float(parts[10])
            y = float(parts[11])
            z = float(parts[12])
        except (ValueError, TypeError):
            continue
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            continue
        atom = {
            "group": parts[0],
            "element": parts[2],
            "atom_name": parts[3],
            "comp_id": parts[5],
            "residue": residue,
            "chain": parts[9],
            "x": x,
            "y": y,
            "z": z,
        }
        atoms.append(atom)
    return atoms

def contact_residues(atoms, ligand_chain="B", cutoff=4.0):
    if not isinstance(atoms, list):
        raise ValueError("atoms must be a list")
    for atom in atoms:
        if not isinstance(atom, dict):
            raise ValueError("atoms must contain only dicts")
        required = ("group", "element", "atom_name", "comp_id", "residue", "chain", "x", "y", "z")
        for key in required:
            if key not in atom:
                raise ValueError("each atom must contain all required keys")
    if not isinstance(ligand_chain, str) or ligand_chain == "" or ligand_chain.strip() != ligand_chain:
        raise ValueError("ligand_chain must be a clean non-empty string")
    _validate_positive_finite(cutoff, "cutoff")

    ligand_atoms = []
    for atom in atoms:
        if atom["group"] == "HETATM" and atom["chain"] == ligand_chain:
            ligand_atoms.append(atom)
    if not ligand_atoms:
        return []

    ligand_coords = []
    for atom in ligand_atoms:
        ligand_coords.append((atom["x"], atom["y"], atom["z"]))

    protein_groups = {}
    for atom in atoms:
        if atom["group"] != "ATOM":
            continue
        key = (atom["chain"], atom["residue"], atom["comp_id"])
        if key not in protein_groups:
            protein_groups[key] = {
                "chain": atom["chain"],
                "residue": atom["residue"],
                "amino_acid": atom["comp_id"],
                "coords": [],
            }
        protein_groups[key]["coords"].append((atom["x"], atom["y"], atom["z"]))

    rows = []
    for key, group in protein_groups.items():
        coords = group["coords"]
        if not coords:
            continue
        min_sq = None
        for cx, cy, cz in coords:
            for lx, ly, lz in ligand_coords:
                dx = cx - lx
                dy = cy - ly
                dz = cz - lz
                sq = dx * dx + dy * dy + dz * dz
                if min_sq is None or sq < min_sq:
                    min_sq = sq
        min_distance = min_sq ** 0.5
        if min_distance <= cutoff:
            rows.append({
                "chain": key[0],
                "residue": key[1],
                "amino_acid": key[2],
                "min_distance": min_distance,
                "atom_count": len(coords),
            })
    return sorted(rows, key=_sort_key)

def reactive_sites(contacts, cutoff=5.0):
    if not isinstance(contacts, list):
        raise ValueError("contacts must be a list")
    for row in contacts:
        if not isinstance(row, dict):
            raise ValueError("contacts must contain only dicts")
        required = ("chain", "residue", "amino_acid", "min_distance", "atom_count")
        for key in required:
            if key not in row:
                raise ValueError("each contact row must contain all required keys")
    _validate_positive_finite(cutoff, "cutoff")

    filtered = []
    for row in contacts:
        if row["amino_acid"] in REACTIVE_RESIDUES and row["min_distance"] <= cutoff:
            copied = {
                "chain": row["chain"],
                "residue": row["residue"],
                "amino_acid": row["amino_acid"],
                "min_distance": row["min_distance"],
                "atom_count": row["atom_count"],
            }
            filtered.append(copied)
    return sorted(filtered, key=_sort_key)
