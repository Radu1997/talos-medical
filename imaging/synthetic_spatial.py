"""Synthetic breast spatial transcriptomics derived from the cohort's variants.

HONESTLY SYNTHETIC — this is a biologically-motivated *prior*, NOT real Visium /
Xenium / CosMx data.  It encodes the known breast tissue architecture (ductal /
lobular epithelium embedded in adipose, a desmoplastic fibroblast stroma, an
immune infiltrate and continuous vasculature) and seeds a tumour whose
subclonal structure is derived from the recorded variant allele frequencies.

Cell-type marker panels are the standard breast markers; expression is a
deterministic pseudo-profile so the tissue geometry — not the counts — is what
the downstream segmentation consumes.
"""

import numpy as np

# cell type -> (marker panel, RGB colour, tissue class it maps to)
CELL_TYPES = {
    'adipose': (['ADIPOQ', 'PLIN1', 'FABP4', 'LEP'], (240, 226, 190), 'adipose'),
    'fibroblast': (['COL1A1', 'COL3A1', 'FAP', 'PDGFRB'], (205, 200, 195), 'fibrous'),
    'luminal_epithelial': (['KRT8', 'KRT18', 'ESR1', 'PGR', 'ERBB2'], (205, 180, 190), 'glandular'),
    'basal_myoepithelial': (['KRT5', 'KRT14', 'TP63', 'ACTA2'], (175, 155, 125), 'glandular'),
    'endothelial': (['PECAM1', 'VWF', 'CDH5'], (200, 60, 60), 'vessel'),
    'immune': (['CD3D', 'CD8A', 'CD68', 'LYZ', 'MS4A1'], (90, 160, 210), 'immune'),
    'tumour': (['KRT8', 'KRT18', 'EPCAM', 'MKI67'], (230, 90, 60), 'tumour'),
    'necrotic': ([], (58, 42, 62), 'necrotic'),
}

CELL_ORDER = list(CELL_TYPES)


def derive_subclones(variants, purity=0.72):
    """Turn recorded VAFs into cancer-cell fractions, clone sizes and a trunk/branch order.

    CCF = VAF / purity (clipped).  The highest-CCF variant is the trunk clone; the
    lower ones are nested branches.  This is the standard clonal-deconvolution
    heuristic, not a full phylogenetic fit.

    Display-only: these clone fractions position render rings. They are NOT an
    effect input; the model effect stays ``clip(pathogenicity)``.
    """
    clones = []
    for v in variants or []:
        vaf = float(v.get('vaf') or 0.0)
        ccf = float(min(1.0, max(0.0, vaf / max(purity, 0.1))))
        clones.append(
            {
                'gene': v.get('gene'),
                'hgvs': v.get('hgvs'),
                'vaf': round(vaf, 4),
                'ccf': round(ccf, 3),
                'effect': float(v.get('effect') or 0.0),
            }
        )
    clones.sort(key=lambda c: (-c['ccf'], -(c['effect'])))
    for i, c in enumerate(clones):
        c['clone_id'] = f'clone_{i + 1}'
        c['rank'] = 'trunk' if i == 0 else 'branch'
        c['fraction'] = c['ccf']
    return clones


def generate_spatial(variants, size=64, seed=0, purity=0.72, growth=1.0):
    """Return a dict of cell-type fraction maps (size x size) plus subclone metadata."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(float)
    comp = {k: np.zeros((size, size), dtype=np.float32) for k in CELL_ORDER}
    comp['adipose'][:] = 1.0

    # --- ductal / lobular architecture -------------------------------------
    for _ in range(14):
        dx = float(rng.uniform(0.08, 0.92) * size)
        dy = float(rng.uniform(0.08, 0.92) * size)
        r = float(rng.uniform(3.0, 7.0))
        dist = np.hypot(xx - dx, yy - dy)
        comp['luminal_epithelial'] += np.exp(-((dist - r * 0.6) ** 2) / (2 * (r * 0.45) ** 2))
        comp['basal_myoepithelial'] += 0.8 * np.exp(-((dist - r * 0.85) ** 2) / (2 * (r * 0.22) ** 2))
        comp['fibroblast'] += 0.6 * np.exp(-((dist - r * 1.35) ** 2) / (2 * (r * 0.55) ** 2))

    # --- tumour clone: irregular expanding epithelium ----------------------
    cx, cy = size / 2.0, size / 2.0
    ang = np.arctan2(yy - cy, xx - cx)
    rad = np.hypot((xx - cx), (yy - cy) / 0.88)
    wobble = 1.0 + 0.16 * np.sin(3 * ang) + 0.09 * np.sin(7 * ang + 1.3) + 0.05 * np.sin(11 * ang)
    eff = float(np.mean([float(v.get('effect', 0.5)) for v in variants])) if variants else 0.5
    eff = min(1.0, max(0.0, eff))
    effect_scale = 0.85 + 0.45 * eff
    base_r = size * 0.24 * growth * effect_scale
    necro_r = size * 0.16 * growth * effect_scale
    tumour = rad < base_r * wobble
    comp['tumour'] += tumour.astype(np.float32)

    clones = derive_subclones(variants, purity=purity)
    for i, clone in enumerate(clones):
        r0 = size * (0.03 + 0.05 * i) * effect_scale
        r1 = r0 + size * 0.035
        clone['spatial_ring_um'] = round(175.0 * (r0 + r1) / 2.0, 1)

    tf = tumour.astype(np.float32)
    for k in ('adipose', 'fibroblast', 'luminal_epithelial', 'basal_myoepithelial'):
        comp[k] = comp[k] * (1.0 - tf)
    comp['tumour'] = np.maximum(comp['tumour'], tf)

    rim = (~tumour) & (rad > base_r) & (rad < base_r * 1.45)
    rf = rim.astype(np.float32)
    comp['adipose'] = comp['adipose'] * (1.0 - 0.8 * rf)
    comp['fibroblast'] = comp['fibroblast'] * (1.0 - 0.5 * rf)
    comp['immune'] = np.maximum(comp['immune'], 0.9 * rf)

    core = tumour & (rad < necro_r)
    cf = core.astype(np.float32)
    comp['tumour'] = comp['tumour'] * (1.0 - cf)
    comp['necrotic'] = np.maximum(comp['necrotic'], cf)

    # --- continuous vasculature -------------------------------------------
    vessel = np.zeros((size, size), dtype=np.float32)
    for _ in range(6):
        cz, cxx = float(rng.integers(0, size)), float(rng.integers(0, size))
        ang_d = float(rng.uniform(0, 2 * np.pi))
        for _ in range(int(size * 1.5)):
            iz, iy = int(round(cz)), int(round(cxx))
            if 0 <= iz < size and 0 <= iy < size:
                vessel[max(0, iz - 1) : iz + 2, max(0, iy - 1) : iy + 2] += 1.0
            ang_d += float(rng.normal() * 0.25)
            cz += np.cos(ang_d) * 0.8
            cxx += np.sin(ang_d) * 0.8
            if not (0 <= cz < size and 0 <= cxx < size):
                break
    vf = np.clip(vessel, 0, 1)
    comp['adipose'] = comp['adipose'] * (1.0 - 0.7 * vf)
    comp['fibroblast'] = comp['fibroblast'] * (1.0 - 0.4 * vf)
    comp['endothelial'] = np.maximum(comp['endothelial'], 0.95 * vf)

    # --- normalise ---------------------------------------------------------
    total = np.zeros((size, size), dtype=np.float32)
    for k in comp:
        total += comp[k]
    total = np.maximum(total, 1e-6)
    for k in comp:
        comp[k] = comp[k] / total

    expression = {}
    for v in variants or []:
        gene = v.get('gene')
        if not gene:
            continue
        ef = float(v.get('effect', 0.5))
        expression[gene] = ((tf - cf) * (0.3 + 0.7 * ef)).astype(np.float32)
    return {
        'composition': comp,
        'subclones': clones,
        'size': size,
        'expression': expression,
        'effect_scale': round(effect_scale, 3),
        'tumour_radius_vox': round(float(base_r), 2),
        'necrotic_radius_vox': round(float(necro_r), 2),
        'interpretation': 'Synthetic spatial transcriptomics (biologically motivated prior, not real data).',
        'markers': {k: CELL_TYPES[k][0] for k in CELL_ORDER},
    }


def dominant_tissue(spatial):
    """Argmax cell type per spot -> the tissue class string map."""
    comp = spatial['composition']
    size = spatial['size']
    stack = np.stack([comp[k] for k in CELL_ORDER], axis=-1)
    idx = np.argmax(stack, axis=-1)
    classes = np.empty((size, size), dtype=object)
    for i, k in enumerate(CELL_ORDER):
        classes[idx == i] = CELL_TYPES[k][2]
    return classes


# tissue class ids (must match tissue_segmentation.CLASS_NAME ordering)
_TISSUE_ID = {
    'adipose': 0,
    'fibrous': 1,
    'glandular': 2,
    'tumour': 3,
    'necrotic': 4,
    'immune': 5,
    'vessel': 6,
}


# ---------------------------------------------------------------------------
# Pathology-informed morphological priors.
#
# These are *textbook* tendencies, not measurements: lobular carcinoma is
# diffusely infiltrative and characteristically lacks a desmoplastic reaction,
# ductal carcinoma is mass-forming with a strong desmoplastic stroma, and
# higher grade means more irregularity and more necrosis.
# ---------------------------------------------------------------------------
HISTOLOGY_PRIOR = {
    'invasive lobular carcinoma': {'spic': 0.20, 'caf': 0.12, 'necro': 0.70, 'diffuse': 0.80},
    'mixed invasive carcinoma': {'spic': 0.55, 'caf': 0.24, 'necro': 0.90, 'diffuse': 0.45},
    'invasive ductal carcinoma': {'spic': 0.90, 'caf': 0.36, 'necro': 1.10, 'diffuse': 0.20},
}
SITE_PRIOR = {
    'liver': {'ecc': 1.10, 'irreg': 0.55},
    'bone': {'ecc': 0.95, 'irreg': 1.45},
    'lymph_node': {'ecc': 1.75, 'irreg': 0.65},
    'lung': {'ecc': 1.15, 'irreg': 0.95},
}
GRADE_SCALE = {1: 0.70, 2: 1.00, 3: 1.30}
STAGE_SCALE = {'II': 0.90, 'III': 1.00, 'IV': 1.15}


def conditioning_prior(conditioning):
    """Map clinical covariates to shape / stroma / necrosis parameters."""
    c = conditioning or {}
    hist = HISTOLOGY_PRIOR.get(c.get('histology') or '', HISTOLOGY_PRIOR['invasive ductal carcinoma'])
    site = SITE_PRIOR.get(c.get('site') or '', {'ecc': 1.10, 'irreg': 1.00})
    gs = GRADE_SCALE.get(int(c.get('grade') or 2), 1.00)
    ss = STAGE_SCALE.get(c.get('stage') or 'III', 1.00)
    return {
        'spic': float(min(1.0, hist['spic'] * gs)),
        'caf': float(min(0.50, hist['caf'] * gs * ss)),
        'necro': float(hist['necro'] * gs * ss),
        'ecc': float(site['ecc']),
        'irreg': float(site['irreg'] * gs),
        'diffuse': float(hist['diffuse']),
    }


def generate_spatial_3d(variants, size=64, growth=1.0, seed=0, purity=0.72, conditioning=None):
    """3D variant of :func:`generate_spatial` for the volumetric render.

    ``growth`` scales the tumour radius across the diachronic snapshots.
    ``conditioning`` carries histology/grade/site/stage and shapes the contour,
    stroma cuff and necrotic core per patient.
    """
    pr = conditioning_prior(conditioning)
    rng = np.random.default_rng(seed)
    zz, yy, xx = np.indices((size, size, size)).astype(np.float32)
    comp = {k: np.zeros((size, size, size), dtype=np.float32) for k in CELL_ORDER}
    comp['adipose'][:] = 1.0

    e = np.zeros((size, size, size), dtype=np.float32)
    b = np.zeros((size, size, size), dtype=np.float32)
    f = np.zeros((size, size, size), dtype=np.float32)
    for _ in range(16):
        dx, dy, dz = (float(rng.uniform(0.1, 0.9) * size) for _ in range(3))
        r = float(rng.uniform(4.0, 8.0))
        dist = np.sqrt((xx - dx) ** 2 + (yy - dy) ** 2 + (zz - dz) ** 2)
        e += np.exp(-((dist - r * 0.5) ** 2) / (2 * (r * 0.40) ** 2))
        b += 0.7 * np.exp(-((dist - r * 0.9) ** 2) / (2 * (r * 0.22) ** 2))
        f += 0.6 * np.exp(-((dist - r * 1.4) ** 2) / (2 * (r * 0.55) ** 2))
    # the ducts replace the adipose: epithelial core + basal ring + fibroblast cuff
    duct = np.clip(e + b + f, 0.0, 1.0)
    denom = e + b + f + 1e-6
    comp['luminal_epithelial'] = e / denom * duct
    comp['basal_myoepithelial'] = b / denom * duct
    comp['fibroblast'] = f / denom * duct
    comp['adipose'] = 1.0 - duct

    c0 = size / 2.0
    ang = np.arctan2(yy - c0, xx - c0)
    # site eccentricity: lymph-node deposits are ovoid, bone lesions compact
    ey = 1.0 / (0.88 * pr['ecc'])
    ez = 1.0 / (0.90 * pr['ecc'])
    rad = np.sqrt((xx - c0) ** 2 + ((yy - c0) * ey) ** 2 + ((zz - c0) * ez) ** 2)
    # spiculation: high-grade ductal tumours read irregular; lobular are smoother
    wobble = (
        1.0
        + (0.06 + 0.10 * pr['spic']) * np.sin(3 * ang)
        + (0.03 + 0.09 * pr['spic']) * np.sin(7 * ang + 1.3)
        + 0.07 * pr['irreg'] * np.sin(11 * ang + 0.7)
        + 0.05 * pr['irreg'] * np.sin(17 * ang + 2.1)
    )
    eff = float(np.mean([float(v.get('effect', 0.5)) for v in variants])) if variants else 0.5
    eff = min(1.0, max(0.0, eff))
    effect_scale = 0.85 + 0.45 * eff
    base_r = size * 0.24 * growth * effect_scale
    necro_r = size * 0.16 * growth * effect_scale * pr['necro']
    tumour = rad < base_r * wobble

    tf = tumour.astype(np.float32)
    for k in ('adipose', 'fibroblast', 'luminal_epithelial', 'basal_myoepithelial'):
        comp[k] = comp[k] * (1.0 - tf)

    # lobular tumours infiltrate diffusely: soften the leading edge into a
    # partial-volume fringe instead of a sharp wall
    if pr['diffuse'] > 0.35:
        fringe = (~tumour) & (rad < base_r * (1.0 + 0.28 * pr['diffuse']))
        tf = np.clip(tf + fringe.astype(np.float32) * 0.45 * pr['diffuse'], 0.0, 1.0)
    comp['tumour'] = np.maximum(comp['tumour'], tf)

    # desmoplastic cuff: fibroblast-dominant in ductal, immune-dominant in lobular
    rim = (~tumour) & (rad > base_r) & (rad < base_r * 1.45)
    rf = rim.astype(np.float32)
    caf_share = float(min(0.85, 0.25 + 1.8 * pr['caf']))
    comp['adipose'] = comp['adipose'] * (1.0 - 0.8 * rf)
    comp['fibroblast'] = comp['fibroblast'] * (1.0 - 0.6 * rf) + caf_share * 1.15 * rf
    comp['immune'] = np.maximum(comp['immune'], (1.0 - caf_share) * 1.25 * rf)

    core = tumour & (rad < necro_r)
    cf = core.astype(np.float32)
    comp['tumour'] = comp['tumour'] * (1.0 - cf)
    comp['necrotic'] = np.maximum(comp['necrotic'], cf)

    # continuous 3D vasculature
    vessel = np.zeros((size, size, size), dtype=np.float32)
    for _ in range(7):
        pz = float(rng.integers(0, size))
        py = float(rng.integers(0, size))
        px = float(rng.integers(0, size))
        ang_xy = float(rng.uniform(0, 2 * np.pi))
        ang_z = float(rng.uniform(-0.4, 0.4))
        for _ in range(int(size * 1.6)):
            iz, iy, ix = int(round(pz)), int(round(py)), int(round(px))
            if 0 <= iz < size and 0 <= iy < size and 0 <= ix < size:
                vessel[max(0, iz - 1) : iz + 2, max(0, iy - 1) : iy + 2, max(0, ix - 1) : ix + 2] += 1.0
            ang_xy += float(rng.normal() * 0.22)
            ang_z += float(rng.normal() * 0.08)
            pz += np.sin(ang_z) * 0.8
            py += np.sin(ang_xy) * 0.8
            px += np.cos(ang_xy) * 0.8
            if not (0 <= pz < size and 0 <= py < size and 0 <= px < size):
                break
    vf = np.clip(vessel, 0, 1)
    comp['adipose'] = comp['adipose'] * (1.0 - 0.7 * vf)
    comp['fibroblast'] = comp['fibroblast'] * (1.0 - 0.4 * vf)
    comp['endothelial'] = np.maximum(comp['endothelial'], 0.95 * vf)

    total = np.zeros((size, size, size), dtype=np.float32)
    for k in comp:
        total += comp[k]
    total = np.maximum(total, 1e-6)
    for k in comp:
        comp[k] = comp[k] / total
    expression = {}
    for v in variants or []:
        gene = v.get('gene')
        if not gene:
            continue
        ef = float(v.get('effect', 0.5))
        expression[gene] = ((tf - cf) * (0.3 + 0.7 * ef)).astype(np.float32)
    return {
        'composition': comp,
        'subclones': derive_subclones(variants, purity=purity),
        'size': size,
        'growth': growth,
        'expression': expression,
        'effect_scale': round(effect_scale, 3),
        'tumour_radius_vox': round(float(base_r), 2),
        'necrotic_radius_vox': round(float(necro_r), 2),
        'prior': pr,
        'conditioning': conditioning,
        'interpretation': 'Synthetic 3D spatial transcriptomics prior (pathology-conditioned).',
    }


def dominant_tissue_3d(spatial):
    comp = spatial['composition']
    size = spatial['size']
    stack = np.stack([comp[k] for k in CELL_ORDER], axis=-1)
    idx = np.argmax(stack, axis=-1)
    classes = np.zeros((size, size, size), dtype=np.uint8)
    for i, k in enumerate(CELL_ORDER):
        classes[idx == i] = _TISSUE_ID[CELL_TYPES[k][2]]
    return classes
