"""Impute spatial omics (tumour contour + stroma) and copy-number-aware CCF.

HONESTLY IMPUTED — these are model-derived, not measured.  They are reverse
engineered from the tumour size that the render already uses, so the geometry and
the clonal fractions stay self-consistent with the volume.

COMPUTED-BUT-UNUSED: the CCFs below are *designed* by rank (trunk 1.0, then
0.75, 0.4125, 0.2269, ...), with the recorded VAFs solved backwards from that
pyramid.  They are not fitted to data and nothing in the effect model consumes
them.  The effect remains ``clip(pathogenicity)``; see
``onkorag.development.local_cohort_handlers._effect_from_vector`` and
docs/product/09_effect_vs_outcome.md.

Two products, attached to each case's FHIR bundle as
``urn:onkorag:spatial-omics`` and ``urn:onkorag:cn-aware-ccf``:

1. A Visium-style grid of spots carrying the tumour contour (irregular lobulated
   boundary), a cancer-associated fibroblast (CAF) cuff and an immune infiltrate,
   sized to the tumour diameter in mm.
2. Copy-number-aware cancer cell fractions: ``CCF = VAF · (purity·CNt + 2(1−purity)) / (purity·CNv)``
   with a per-gene copy-number prior (amplifications raise CNt, deletions lower it).
"""
import numpy as np

# Provenance labels for the designed CCF artefacts.  Kept here so the tool, the
# FHIR summary and the regression tests all use one string.
CCF_STATUS = 'computed_but_unused_by_model'
CCF_PROVENANCE = 'designed_clonal_pyramid_not_fitted'
CCF_EFFECT_FORMULA = 'clip(pathogenicity)'
CCF_NOTE = ('Cancer-cell fractions are designed from a ranked clonal pyramid '
            '(1.0, then 0.75, 0.4125, 0.2269, ...), not fitted. They are stored for '
            'provenance and are not an input to the effect model: effect = clip(pathogenicity).')

# per-gene copy-number prior (total copies in the tumour); 2 = diploid
GENE_CN_PRIOR = {
    'ERBB2': 4.5, 'MYC': 3.6, 'CCND1': 3.2, 'EGFR': 3.0, 'FGFR1': 3.5,
    'PIK3CA': 2.4, 'AKT1': 2.2, 'KRAS': 2.2, 'HRAS': 2.2, 'NRAS': 2.2,
    'PTEN': 1.0, 'RB1': 1.5, 'CDH1': 1.5, 'BRCA1': 2.0, 'BRCA2': 2.0,
    'TP53': 2.0, 'APC': 2.0, 'CHEK2': 2.0, 'PALB2': 2.0, 'ATM': 2.0,
    'ESR1': 2.0, 'PGR': 2.0, 'GATA3': 2.0, 'TUBB6': 2.0,
}

PITCH_MM = 0.175  # matches the 175 µm render voxel
GRID = 64


def gene_copy_number(gene):
    return float(GENE_CN_PRIOR.get(gene or '', 2.0))


def copy_number_aware_ccf(vaf, purity, gene, cn_variant=1.0):
    """Fraction of tumour cells carrying the variant, adjusted for purity + local CN.

    Published for provenance only: this is not an effect input.  The cohort effect
    stays ``clip(pathogenicity)`` and never reads this value.
    """
    purity = float(min(0.95, max(0.05, purity)))
    cn_t = gene_copy_number(gene)
    n_total = purity * cn_t + 2.0 * (1.0 - purity)
    denom = purity * max(cn_variant, 1e-6)
    ccf = (float(vaf) * n_total) / denom
    return float(min(1.0, max(0.0, ccf)))


def impute_spatial_omics(size_mm, variants, purity=0.6, seed=0, conditioning=None):
    """Reverse-engineer a spot grid from the tumour diameter (mm).

    ``conditioning`` (histology/grade/site/stage) shapes the contour, the
    desmoplastic cuff width and its fibroblast-vs-immune composition.
    """
    from onkorag.imaging.synthetic_spatial import conditioning_prior
    pr = conditioning_prior(conditioning)
    rng = np.random.default_rng(seed)
    r_mm = max(0.5, float(size_mm) / 2.0)
    r_grid = r_mm / PITCH_MM
    grid = max(GRID, int(np.ceil(2.0 * r_grid)) + 24)
    yy, xx = np.mgrid[0:grid, 0:grid].astype(float)
    c = grid / 2.0
    ang = np.arctan2(yy - c, xx - c)
    ey = 1.0 / pr['ecc']
    rad = np.hypot(xx - c, (yy - c) * ey)
    wobble = (1.0
              + (0.06 + 0.10 * pr['spic']) * np.sin(3 * ang)
              + (0.03 + 0.09 * pr['spic']) * np.sin(7 * ang + 1.3)
              + 0.07 * pr['irreg'] * np.sin(11 * ang + 0.7)
              + 0.05 * pr['irreg'] * np.sin(17 * ang + 2.1))
    edge = r_grid * wobble
    tumour = rad < edge
    # cuff geometry + composition follow the desmoplastic prior
    caf_w = 3.0 + 12.0 * pr['caf']
    imm_w = 2.0 + 6.0 * (1.0 - pr['caf'])
    caf = (~tumour) & (rad < edge + caf_w)
    immune = (~tumour) & (rad < edge + imm_w) & (rng.random((grid, grid)) > 0.55)
    adipose = ~(tumour | caf | immune)

    from scipy.ndimage import binary_erosion
    contour = tumour & ~binary_erosion(tumour)

    expr = {}
    for v in variants or []:
        g = v.get('gene')
        if g:
            expr[g] = (tumour.astype(np.float32)
                       * (0.3 + 0.7 * float(v.get('effect', 0.5)))).astype(np.float32)

    comp = {'tumour': tumour, 'caf': caf, 'immune': immune, 'adipose': adipose}
    frac = {k: round(float(v.mean()), 4) for k, v in comp.items()}

    return {
        'tumour_diameter_mm': round(float(size_mm), 1),
        'tumour_radius_grid': round(float(r_grid), 2),
        'grid': int(grid),
        'pitch_um': int(PITCH_MM * 1000),
        'n_tumour_spots': int(tumour.sum()),
        'n_contour_spots': int(contour.sum()),
        'cell_type_fractions': frac,
        'expression_genes': list(expr.keys()),
        'composition': comp,
        'contour': contour,
        'expression': expr,
        'prior': pr,
        'conditioning': conditioning,
        'provenance': 'imputed_from_tumour_size',
    }


def summarise_for_fhir(spatial, ccf_rows):
    """Compact JSON-safe summary to store in the FHIR bundle."""
    return {
        'tumourDiameterMm': spatial['tumour_diameter_mm'],
        'tumourRadiusGrid': spatial['tumour_radius_grid'],
        'grid': spatial.get('grid'),
        'pitchUm': spatial['pitch_um'],
        'nTumourSpots': spatial['n_tumour_spots'],
        'nContourSpots': spatial['n_contour_spots'],
        'cellTypeFractions': spatial['cell_type_fractions'],
        'expressionGenes': spatial['expression_genes'],
        'conditioning': spatial.get('conditioning'),
        'morphologyPrior': spatial.get('prior'),
        'source': 'synthetic spatial omics imputation (not measured)',
        'subclones': ccf_rows,
        'subclonesStatus': CCF_STATUS,
        'subclonesProvenance': CCF_PROVENANCE,
        'subclonesNote': CCF_NOTE,
    }
