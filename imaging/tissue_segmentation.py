"""Voxel-wise segmentation of the breast tumour + surrounding tissue with biochemical properties.

Takes the 3D Cellular-Potts lattice (tumour / necrotic / stroma) and segments the
surrounding stroma into adipose, fibrous (reactive/desmoplastic rim), glandular
lobules, immune infiltrate and blood vessels, then attaches the literature
biochemical properties to every voxel.

The segmentation is a deterministic, distance-based model of the tumour
microenvironment: a fibrous rim hugs the tumour, immune cells cluster at the
invasive front, vessels and lobules are scattered in the surrounding fat.
"""

import numpy as np

from onkorag.imaging.breast_tissue_properties import TISSUE_PROPERTIES, TISSUE_ORDER

# class id -> key
CLASS_ID = {i: k for i, k in enumerate(TISSUE_ORDER)}
CLASS_NAME = {k: i for i, k in enumerate(TISSUE_ORDER)}


def _dist_to_tumour(tumour_mask):
    """Euclidean distance of every voxel to the nearest tumour voxel (voxel units)."""
    from scipy.ndimage import distance_transform_edt

    return distance_transform_edt(~tumour_mask)


def segment_surrounding_tissue(lattice, site_types, rng_seed=0):
    """Return (class_ids, properties) for a (D,H,W) lattice.

    The adipose tissue fills the whole cube (it is the bounding box / strict
    coordinate system of the sample).  The tumour and necrotic core sit inside;
    a desmoplastic fibrous rim hugs the tumour, an immune infiltrate clusters at
    the invasive front, and blood vessels are continuous random-walk tubes that
    thread through the surrounding stroma rather than isolated dots.
    """
    rng = np.random.default_rng(rng_seed)
    shape = site_types.shape
    zz, yy, xx = np.indices(shape)
    tumour = site_types == 1
    necrotic = site_types == 2

    classes = np.zeros(shape, dtype=np.int8)
    classes[tumour] = CLASS_NAME['tumour']
    classes[necrotic] = CLASS_NAME['necrotic']

    surrounding = ~(tumour | necrotic)
    d = _dist_to_tumour(tumour)

    # glandular lobules: ellipsoidal clusters in the surrounding fat
    glandular = np.zeros(shape, dtype=bool)
    for _ in range(18):
        cz, cy, cx = (float(rng.integers(0, s)) for s in shape)
        rz, ry, rx = (float(rng.integers(3, 6)) for _ in range(3))
        bl = (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 + ((zz - cz) / rz) ** 2) <= 1.0
        glandular |= bl & surrounding & (d > 7)

    # continuous blood vessels: random-walk tubes rasterised locally
    vessel = np.zeros(shape, dtype=bool)

    def _stamp(cz, cy, cx, r=1.5):
        iz, iy, ix = int(round(cz)), int(round(cy)), int(round(cx))
        if not (0 <= iz < shape[0] and 0 <= iy < shape[1] and 0 <= ix < shape[2]):
            return
        z0, z1 = max(0, iz - 2), min(shape[0], iz + 3)
        y0, y1 = max(0, iy - 2), min(shape[1], iy + 3)
        x0, x1 = max(0, ix - 2), min(shape[2], ix + 3)
        sub = (
            (xx[z0:z1, y0:y1, x0:x1] - cx) ** 2
            + (yy[z0:z1, y0:y1, x0:x1] - cy) ** 2
            + (zz[z0:z1, y0:y1, x0:x1] - cz) ** 2
        ) <= r * r
        vessel[z0:z1, y0:y1, x0:x1] |= sub

    def _grow(cz, cy, cx, dz, dy, dx, steps):
        for _ in range(steps):
            _stamp(cz, cy, cx)
            cz += dz * 0.7
            cy += dy * 0.7
            cx += dx * 0.7
            dz += rng.normal() * 0.28
            dy += rng.normal() * 0.28
            dx += rng.normal() * 0.28
            nn = np.sqrt(dz * dz + dy * dy + dx * dx) + 1e-9
            dz, dy, dx = dz / nn, dy / nn, dx / nn
            _stamp(cz, cy, cx, 1.1)
            if rng.random() < 0.03:
                # a short branch
                bz, by, bx = cz, cy, cx
                for _ in range(int(rng.integers(6, 18))):
                    _stamp(bz, by, bx, 1.1)
                    bz += dz * 0.6 + rng.normal() * 0.3
                    by += dy * 0.6 + rng.normal() * 0.3
                    bx += dx * 0.6 + rng.normal() * 0.3
            if not (1 <= cz < shape[0] - 1 and 1 <= cy < shape[1] - 1 and 1 <= cx < shape[2] - 1):
                break

    for _ in range(10):
        cz, cy, cx = (float(rng.integers(2, s - 2)) for s in shape)
        dz, dy, dx = (float(v) for v in rng.normal(size=3))
        nn = np.sqrt(dz * dz + dy * dy + dx * dx) + 1e-9
        _grow(cz, cy, cx, dz / nn, dy / nn, dx / nn, int(rng.integers(35, 80)))
    vessel &= surrounding & (d > 2)

    # fibrous rim hugging the tumour (desmoplastic / reactive stroma)
    fibrous = surrounding & (d <= 2.5)
    # immune infiltrate clustered at the invasive front
    immune = surrounding & (d > 2.5) & (d <= 5.5) & (rng.random(shape) > 0.55)
    # adipose = everything else (the background / bounding box)
    adipose = surrounding & ~fibrous & ~immune & ~glandular & ~vessel

    classes[fibrous] = CLASS_NAME['fibrous']
    classes[immune] = CLASS_NAME['immune']
    classes[glandular] = CLASS_NAME['glandular']
    classes[vessel] = CLASS_NAME['vessel']
    classes[adipose] = CLASS_NAME['adipose']

    # build property arrays efficiently
    conductivity = np.zeros(shape)
    resistivity = np.zeros(shape)
    permittivity = np.zeros(shape)
    stiffness = np.zeros(shape)
    diffusion = np.zeros(shape)
    oxygen = np.zeros(shape)
    perfusion = np.zeros(shape)
    for key in TISSUE_ORDER:
        p = TISSUE_PROPERTIES[key]
        m = classes == CLASS_NAME[key]
        conductivity[m] = p.conductivity_s_m
        resistivity[m] = p.resistivity_ohm_m
        permittivity[m] = p.permittivity
        stiffness[m] = p.stiffness_kpa
        diffusion[m] = p.diffusion_mm2_s
        oxygen[m] = p.oxygen_ml_dl
        perfusion[m] = p.perfusion

    return classes, {
        'conductivity_s_m': conductivity,
        'resistivity_ohm_m': resistivity,
        'permittivity': permittivity,
        'stiffness_kpa': stiffness,
        'diffusion_mm2_s': diffusion,
        'oxygen_ml_dl': oxygen,
        'perfusion': perfusion,
    }
