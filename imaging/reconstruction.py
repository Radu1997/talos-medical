"""3D reconstruction from serial sections, feature measurement, and intervals.

The pipeline always produces an estimate; what changes is which sources exist:

* **prior only** (no images)  -> intervals from a documented prior band
* **dicom**                   -> MRI-derived features, intervals from the delta
* **wsi**                     -> serial-section 3D reconstruction
* **both**                    -> envelope across sources, narrowed by agreement

Every feature gets an interval and a ``method`` string recording *why* that
interval has the width it does, so nothing is silently presented as exact.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage

from onkorag.imaging.imaging_ingest import (CLASS_ADIPOSE, CLASS_FIBROUS, CLASS_IMMUNE,
                                            CLASS_NECROTIC, CLASS_TUMOUR, CLASS_VESSEL,
                                            segment_mri)

# preference order when several sources estimate the same feature
SOURCE_PRIORITY = ('wsi', 'dicom', 'prior')

FEATURE_UNITS = {
    'tumour_volume_mm3': 'mm^3',
    'tumour_diameter_mm': 'mm',
    'sphericity': 'ratio',
    'tumour_fraction': 'ratio',
    'caf_fraction': 'ratio',
    'immune_fraction': 'ratio',
    'necrotic_fraction': 'ratio',
    'vessel_fraction': 'ratio',
}

# physical domain: these can never be negative
NON_NEGATIVE = ('tumour_volume_mm3', 'tumour_diameter_mm')
# a half-width wider than the value itself is not an estimate, it is a failure;
# cap it so the interval stays interpretable and flag that it was clipped
MAX_REL_HALF_WIDTH = 1.0


@dataclass
class FeatureInterval:
    name: str
    value: float
    low: float
    high: float
    unit: str
    sources: list = field(default_factory=list)
    method: str = ''
    clipped: bool = False

    @property
    def half_width(self):
        return (self.high - self.low) / 2.0

    @property
    def relative_half_width(self):
        return float(self.half_width / abs(self.value)) if abs(self.value) > 1e-9 else 0.0

    def as_dict(self):
        return {'name': self.name, 'value': round(float(self.value), 4),
                'low': round(float(self.low), 4), 'high': round(float(self.high), 4),
                'unit': self.unit, 'sources': list(self.sources), 'method': self.method,
                'clipped': bool(self.clipped)}


# ---------------------------------------------------------------------------
# measurement
# ---------------------------------------------------------------------------
def measure_features(classes, spacing_mm):
    """Measure geometric and compositional features of a class volume."""
    classes = np.asarray(classes)
    vox_mm3 = float(np.prod(spacing_mm))
    n_total = int(classes.size)

    n_tum = int((classes == CLASS_TUMOUR).sum())
    n_nec = int((classes == CLASS_NECROTIC).sum())
    n_caf = int((classes == CLASS_FIBROUS).sum())
    n_imm = int((classes == CLASS_IMMUNE).sum())
    n_ves = int((classes == CLASS_VESSEL).sum())
    n_nonfat = int((classes != CLASS_ADIPOSE).sum())

    vol = n_tum * vox_mm3
    diam = 2.0 * (3.0 * vol / (4.0 * np.pi)) ** (1.0 / 3.0) if vol > 0 else 0.0

    sphericity = 0.0
    idx = np.nonzero(classes == CLASS_TUMOUR)
    if len(idx[0]) > 1:
        extent = [(int(i.max() - i.min()) + 1) * s for i, s in zip(idx, spacing_mm)]
        d_max = max(extent)
        sphere = (np.pi * d_max ** 3) / 6.0
        sphericity = float(min(1.0, vol / sphere)) if sphere > 0 else 0.0

    denom = max(n_nonfat, 1)
    return {
        'tumour_volume_mm3': float(vol),
        'tumour_diameter_mm': float(diam),
        'sphericity': sphericity,
        'tumour_fraction': n_tum / denom,
        'caf_fraction': n_caf / denom,
        'immune_fraction': n_imm / denom,
        'necrotic_fraction': n_nec / denom,
        'vessel_fraction': n_ves / denom,
    }


# ---------------------------------------------------------------------------
# serial-section 3D reconstruction
# ---------------------------------------------------------------------------
def _register_and_resize(classes, conf, shape):
    """Centre a section on its tumour centroid, then resample to ``shape``."""
    target = (shape[0], shape[1])
    tum = classes == CLASS_TUMOUR
    if tum.any():
        cy, cx = ndimage.center_of_mass(tum)
    else:
        cy, cx = np.array(classes.shape) / 2.0
    shift = (classes.shape[0] / 2.0 - cy, classes.shape[1] / 2.0 - cx)
    classes = ndimage.shift(classes, shift, order=0, mode='nearest', cval=CLASS_ADIPOSE)
    conf = ndimage.shift(conf, shift, order=1, mode='nearest', cval=0.0)

    zoom = (target[0] / classes.shape[0], target[1] / classes.shape[1])
    classes = ndimage.zoom(classes, zoom, order=0)
    conf = ndimage.zoom(conf, zoom, order=1)
    out_c = np.full(target, CLASS_ADIPOSE, np.uint8)
    out_f = np.zeros(target, np.float32)
    h = min(target[0], classes.shape[0])
    w = min(target[1], classes.shape[1])
    out_c[:h, :w] = classes[:h, :w]
    out_f[:h, :w] = conf[:h, :w]
    return out_c, out_f


def stack_sections(sections, depth=32, size=64):
    """Stack serial sections into a 3D class volume with linear interpolation."""
    if not sections:
        return None, None
    prepared = [_register_and_resize(s['classes'], s['confidence'], (size, size)) for s in sections]
    n = len(prepared)
    cls = np.zeros((depth, size, size), np.uint8)
    conf = np.zeros((depth, size, size), np.float32)
    for z in range(depth):
        t = z * (n - 1) / max(depth - 1, 1)
        i0 = int(np.floor(t))
        i1 = min(n - 1, i0 + 1)
        f = t - i0
        c0, f0 = prepared[i0]
        c1, f1 = prepared[i1]
        cls[z] = c0 if f < 0.5 else c1
        conf[z] = (1.0 - f) * f0 + f * f1
    return cls, conf


def reconstruct_from_wsi(sections, spacing_mm=None, depth=32, size=64):
    """Serial WSI -> 3D class volume. Spacing defaults from the WSI pitch."""
    cls, conf = stack_sections(sections, depth=depth, size=size)
    if cls is None:
        return None, None, None
    if spacing_mm is None:
        # assume the field of view spans the section width; coarse and honest
        spacing_mm = (1.0, 1.0, 1.0)
    return cls, conf, spacing_mm


def reconstruct_from_dicom(volume):
    """MRI volume -> 3D class volume (tumour / necrotic / stroma / adipose)."""
    mask, conf = segment_mri(volume)
    classes = np.full(mask.shape, CLASS_ADIPOSE, np.uint8)
    # peritumoural stroma shell
    dil = ndimage.binary_dilation(mask, iterations=2)
    classes[dil & ~mask] = CLASS_FIBROUS
    classes[mask] = CLASS_TUMOUR
    # necrotic core: lowest intensity inside the lesion
    if mask.any():
        vals = volume.data[mask]
        if vals.size > 32:
            cut = np.percentile(vals, 20)
            core = mask & (volume.data <= cut)
            classes[core] = CLASS_NECROTIC
    return classes, conf


# ---------------------------------------------------------------------------
# intervals
# ---------------------------------------------------------------------------
def feature_intervals(estimates, mri_features=None, prior_rel=0.35, k=1.5, floor_rel=0.05):
    """Turn per-source estimates into intervals.

    * >=2 sources  -> envelope across them (agreement narrows the interval)
    * MRI present  -> half-width from |value - mri| (the requested rule)
    * prior only   -> documented prior band of +-35 %
    """
    names = set()
    for v in estimates.values():
        names |= set(v)

    out = {}
    for name in sorted(names):
        vals = {src: float(v[name]) for src, v in estimates.items() if name in v}
        point = None
        for src in SOURCE_PRIORITY:
            if src in vals:
                point = vals[src]
                break
        if point is None:
            continue
        unit = FEATURE_UNITS.get(name, '')

        mri = (mri_features or {}).get(name)
        if mri is not None:
            # the requested rule: width is driven by disagreement with the MRI
            deltas = [abs(point - float(mri))] + [abs(v - float(mri)) for v in vals.values()]
            hw = max(k * max(deltas), floor_rel * abs(point))
            lo = min(min(vals.values()), point - hw)
            hi = max(max(vals.values()), point + hw)
            method = 'delta_to_mri'
        elif len(vals) >= 2:
            lo, hi = min(vals.values()), max(vals.values())
            method = 'envelope_across_' + '+'.join(sorted(vals))
        else:
            hw = prior_rel * abs(point)
            lo, hi = point - hw, point + hw
            method = 'prior_only_band'

        if name.endswith('_fraction') or name == 'sphericity':
            lo, hi = max(0.0, lo), min(1.0, hi)
        if name in NON_NEGATIVE:
            lo = max(0.0, lo)
        lo, hi = min(lo, point), max(hi, point)

        clipped = False
        cap = MAX_REL_HALF_WIDTH * abs(point)
        if abs(point) > 1e-9 and (hi - lo) / 2.0 > cap:
            lo, hi = max(0.0, point - cap), point + cap
            if name.endswith('_fraction') or name == 'sphericity':
                lo, hi = max(0.0, lo), min(1.0, hi)
            clipped = True
            method = method + '_capped'

        out[name] = FeatureInterval(name, point, lo, hi, unit,
                                    sorted(vals), method, clipped)
    return out


def high_fix(v):
    return float(v)


def uncertainty_summary(intervals, confidence_maps=None):
    """Aggregate: where is the uncertainty concentrated?"""
    rel = {}
    for name, fi in intervals.items():
        denom = abs(fi.value) if abs(fi.value) > 1e-9 else 1.0
        rel[name] = round(float(fi.half_width / denom), 4)
    ordered = sorted(rel.items(), key=lambda kv: -kv[1])
    return {'relative_half_width': dict(ordered),
            'most_uncertain': [n for n, _ in ordered[:3]],
            'methods': {n: fi.method for n, fi in intervals.items()}}
