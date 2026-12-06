'''Synthetic tumour geometry from fold-derived features.

The physicochemical relationships in this module are AUTHORED, not fitted, and
are not empirically calibrated. They map burial, depth, secondary structure,
and pLDDT values to geometric descriptors.
'''

import numpy as np


def geometry_params(features, base_radius, seed):
    plddt_norm = float(np.clip(float(features['plddt']) / 100.0, 0.0, 1.0))
    depth = float(np.clip(float(features['depth']), 0.0, 1.0))

    radius = float(np.clip(float(base_radius), 2.5, 9.0))
    necrosis = float(np.clip(0.35 + 0.45 * depth + 0.20 * (1.0 - plddt_norm), 0.0, 1.0))
    spiculation = float(np.clip(0.10 + 0.60 * (1.0 - depth) + 0.30 * (1.0 - plddt_norm), 0.0, 1.0))

    secondary = features.get('secondary_structure', 'coil')
    if isinstance(secondary, str):
        secondary = secondary.strip().lower()
    else:
        secondary = 'coil'

    if secondary == 'helix':
        axes_values = (1.25, 0.90, 0.85)
    elif secondary == 'sheet':
        axes_values = (1.15, 1.00, 0.85)
    else:
        axes_values = (1.0, 1.0, 1.0)

    axes_arr = np.asarray(axes_values, dtype=np.float64)
    axes_arr = axes_arr / np.mean(axes_arr)
    axes = (float(axes_arr[0]), float(axes_arr[1]), float(axes_arr[2]))

    lobe_vec = np.asarray([1.0 - depth, 0.0, depth], dtype=np.float64)
    lobe_norm = float(np.linalg.norm(lobe_vec))
    if lobe_norm == 0.0:
        lobe = (1.0, 0.0, 0.0)
    else:
        lobe_vec = lobe_vec / lobe_norm
        lobe = (float(lobe_vec[0]), float(lobe_vec[1]), float(lobe_vec[2]))

    return {
        'radius': radius,
        'necrosis': necrosis,
        'spiculation': spiculation,
        'axes': axes,
        'lobe': lobe,
    }


def deformed_radius(coords, params, seed):
    coords = np.asarray(coords, dtype=np.float64)
    n = coords.shape[0]
    if n == 0:
        return np.empty(0, dtype=np.float64)

    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n)
    wobble = 1.0 + float(params['spiculation']) * 0.35 * noise

    axes = np.asarray(params['axes'], dtype=np.float64)
    scaled = coords / axes
    anisotropic = np.linalg.norm(scaled, axis=1) * float(np.mean(axes))

    lobe = np.asarray(params['lobe'], dtype=np.float64)
    norms = np.linalg.norm(coords, axis=1, keepdims=True)
    unit = np.divide(coords, norms, out=np.zeros_like(coords), where=norms != 0)
    dot = np.maximum(0.0, np.sum(unit * lobe, axis=1))

    lobe_amp = 0.35 * float(params['spiculation']) * float(params['radius'])
    lobe_term = lobe_amp * (dot ** 3)

    return wobble * anisotropic + lobe_term


def radius_field(coords, features, base_radius, seed):
    params = geometry_params(features, base_radius, seed)
    return deformed_radius(coords, params, seed)


def describe_params(params):
    return 'r={:.2f} nec={:.2f} spic={:.2f} axes=({:.2f},{:.2f},{:.2f})'.format(
        float(params['radius']),
        float(params['necrosis']),
        float(params['spiculation']),
        float(params['axes'][0]),
        float(params['axes'][1]),
        float(params['axes'][2]),
    )
