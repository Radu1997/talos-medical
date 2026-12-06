"""Measure residue burial, depth, solvent exposure and secondary structure from coordinates."""
import numpy as np


def _fibonacci_sphere(n_points):
    if n_points <= 0:
        return np.empty((0, 3), dtype=np.float64)
    if n_points == 1:
        return np.array([[0.0, 0.0, 1.0]], dtype=np.float64)
    phi = np.pi * (3.0 - np.sqrt(5.0))
    i = np.arange(n_points)
    y = 1.0 - (2.0 * i) / (n_points - 1)
    r = np.sqrt(1.0 - y * y)
    theta = phi * i
    x = np.cos(theta) * r
    z = np.sin(theta) * r
    return np.column_stack((x, y, z))


def burial_count(coords, target, cutoff=8.0):
    if target < 0 or target >= len(coords):
        raise ValueError('target index out of range')
    coords_arr = np.asarray(coords, dtype=np.float64)
    target_ca = coords_arr[target]
    diffs = coords_arr - target_ca
    dists = np.sqrt(np.sum(diffs * diffs, axis=1))
    mask = np.ones(len(coords), dtype=bool)
    mask[target] = False
    count = int(np.sum((dists <= float(cutoff)) & mask))
    return count


def relative_depth(coords, target):
    if len(coords) == 0:
        return 0.0
    if target < 0 or target >= len(coords):
        return 0.0
    coords_arr = np.asarray(coords, dtype=np.float64)
    centroid = np.mean(coords_arr, axis=0)
    target_ca = coords_arr[target]
    d = float(np.sqrt(np.sum((target_ca - centroid) ** 2)))
    distances = np.sqrt(np.sum((coords_arr - centroid) ** 2, axis=1))
    max_d = float(np.max(distances))
    if max_d == 0.0:
        return 0.5
    depth = 1.0 - d / max_d
    if depth < 0.0:
        depth = 0.0
    elif depth > 1.0:
        depth = 1.0
    return float(depth)


def shrake_rupley_sasa(atoms, radii, n_points=92):
    if len(atoms) == 0 or len(radii) == 0:
        return 0.0
    if len(atoms) != len(radii):
        return 0.0
    if n_points <= 0:
        return 0.0
    n_points = int(n_points)
    atoms_arr = np.asarray(atoms, dtype=np.float64)
    radii_arr = np.asarray(radii, dtype=np.float64)
    directions = _fibonacci_sphere(n_points)
    if directions.shape[0] == 0:
        return 0.0
    probe = 1.4
    n_atoms = atoms_arr.shape[0]
    thresholds = radii_arr + probe
    # Shrake-Rupley samples the probe-expanded sphere (r + 1.4 A), so the area
    # per point must use the SAME expanded radius. Using r_vdw here undercounted
    # SASA by (r/(r+probe))^2 ~ 3.3x for carbon.
    point_areas = 4.0 * np.pi * ((radii_arr + probe) ** 2) / n_points
    total = 0.0
    for i in range(n_atoms):
        if point_areas[i] == 0.0:
            continue
        expanded_radius = radii_arr[i] + probe
        sphere_points = atoms_arr[i] + expanded_radius * directions
        diffs = sphere_points[:, None, :] - atoms_arr[None, :, :]
        dists = np.sqrt(np.sum(diffs * diffs, axis=2))
        inside = dists < thresholds[None, :]
        inside[:, i] = False
        inside_any = np.any(inside, axis=1)
        accessible = int(np.sum(~inside_any))
        total += accessible * point_areas[i]
    return float(total)


def secondary_structure_for(index, helices, sheets):
    for start, end in helices:
        if start <= index <= end:
            return 'helix'
    for start, end in sheets:
        if start <= index <= end:
            return 'sheet'
    return 'coil'


def fold_features(record):
    coords = record['coords']
    atoms = record['atoms']
    radii = record['radii']
    residue_index = record['residue_index']
    helices = record['helices']
    sheets = record['sheets']
    plddt = record['plddt']
    neighbours_8a = record['neighbours_8a']

    if neighbours_8a is not None:
        burial = int(neighbours_8a)
    else:
        if len(coords) == 0:
            burial = 0
        else:
            burial = int(burial_count(coords, residue_index))

    if len(coords) == 0:
        depth = 0.0
    else:
        depth = float(relative_depth(coords, residue_index))

    sasa_total = float(shrake_rupley_sasa(atoms, radii))
    if len(atoms) == 0:
        sasa_per_atom = 0.0
    else:
        sasa_per_atom = sasa_total / float(len(atoms))

    secondary = secondary_structure_for(residue_index, helices, sheets)

    return {
        'burial': burial,
        'depth': depth,
        'sasa_total': sasa_total,
        'sasa_per_atom': sasa_per_atom,
        'secondary_structure': secondary,
        'plddt': float(plddt)
    }
