"""Image ingestion for the tissue-reconstruction pipeline.

Optional by design: the pipeline must run with no images (prior only), so every
loader returns ``(None, reason)`` instead of raising when inputs are absent or
unreadable.

Supported today (given the installed stack — pydicom + PIL, no nibabel/tifffile/
cv2/skimage):

* ``load_dicom_series``  — a directory of DICOM slices -> a 3D intensity volume
  with millimetre spacing, plus a heuristic tumour segmentation.
* ``load_wsi_sections``  — a list of whole-slide images (serial sections) ->
  per-section tissue-class maps via Ruifrok-Johnston stain deconvolution.

The segmenters here are **classical baselines**, not trained models: they are
placeholders for nnU-Net (MRI) and a pathology foundation model (WSI), and they
report a confidence map so downstream interval logic can treat them accordingly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import ndimage

# tissue class ids shared with tissue_segmentation.CLASS_NAME
CLASS_ADIPOSE, CLASS_FIBROUS, CLASS_GLANDULAR = 0, 1, 2
CLASS_TUMOUR, CLASS_NECROTIC, CLASS_IMMUNE, CLASS_VESSEL = 3, 4, 5, 6

DICOM_SUFFIXES = ('', '.dcm', '.ima', '.DCM')


@dataclass
class Volume:
    """A 3D image volume in millimetre space."""
    data: np.ndarray
    spacing_mm: tuple = (1.0, 1.0, 1.0)
    source: str = 'unknown'
    meta: dict = field(default_factory=dict)

    @property
    def shape(self):
        return self.data.shape

    @property
    def extent_mm(self):
        return tuple(n * s for n, s in zip(self.data.shape, self.spacing_mm))


# ---------------------------------------------------------------------------
# DICOM
# ---------------------------------------------------------------------------
def _is_dicom(path: Path) -> bool:
    try:
        import pydicom
        return pydicom.misc.is_dicom(str(path))
    except Exception:
        return False


def load_dicom_series(path) -> tuple[Volume | None, str]:
    """Read a DICOM series directory into a 3D volume. Returns (volume, reason)."""
    root = Path(path)
    if not root.exists():
        return None, f'dicom path not found: {root}'
    try:
        import pydicom
    except Exception:
        return None, 'pydicom not installed'

    files = [p for p in sorted(root.rglob('*')) if p.is_file() and _is_dicom(p)]
    if not files:
        return None, f'no DICOM files under {root}'

    slices = []
    for f in files:
        try:
            ds = pydicom.dcmread(str(f), force=True)
            arr = ds.pixel_array.astype(np.float32)
            slices.append((ds, arr))
        except Exception:
            continue
    if len(slices) < 2:
        return None, f'only {len(slices)} readable DICOM slices'

    def _pos(item):
        ds, _ = item
        try:
            return float(ds.ImagePositionPatient[2])
        except Exception:
            return float(getattr(ds, 'InstanceNumber', 0) or 0)

    slices.sort(key=_pos)
    stack = np.stack([a for _, a in slices], axis=0).astype(np.float32)

    ds0 = slices[0][0]
    try:
        dy, dx = (float(v) for v in ds0.PixelSpacing)
    except Exception:
        dy = dx = float(getattr(ds0, 'SliceThickness', 1.0) or 1.0)
    try:
        dz = float(ds0.SliceThickness)
    except Exception:
        dz = float(abs(_pos(slices[-1]) - _pos(slices[0])) / max(1, len(slices) - 1)) or 1.0
    # some series report spacing in metres
    if dz < 0.01:
        dz *= 1000.0
    if dx < 0.01:
        dx *= 1000.0
    if dy < 0.01:
        dy *= 1000.0

    lo, hi = float(stack.min()), float(stack.max())
    norm = (stack - lo) / max(hi - lo, 1e-6)
    return Volume(norm, (dz, dy, dx), 'dicom',
                  {'slices': len(slices), 'files': len(files)}), 'ok'


def segment_mri(volume: Volume, percentile=88.0) -> tuple[np.ndarray, np.ndarray]:
    """Heuristic lesion segmentation: high-intensity blob, largest component.

    Returns (mask, confidence). Placeholder for a trained segmentation network.
    """
    data = volume.data
    thr = np.percentile(data, percentile)
    mask = data >= thr
    mask = ndimage.binary_opening(mask, iterations=1)
    mask = ndimage.binary_closing(mask, iterations=2)
    lab, n = ndimage.label(mask)
    if n == 0:
        return np.zeros_like(mask, bool), np.zeros_like(data, np.float32)
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    keep = int(np.argmax(sizes)) + 1
    mask = lab == keep
    mask = ndimage.binary_fill_holes(mask)
    # confidence: how far the lesion sits above the threshold, normalised
    conf = np.clip((data - thr) / max(1.0 - thr, 1e-6), 0.0, 1.0) * mask
    return mask, conf.astype(np.float32)


# ---------------------------------------------------------------------------
# WSI
# ---------------------------------------------------------------------------
# Ruifrok & Johnston colour-deconvolution vectors for H&E
_HE = np.array([[0.650, 0.704, 0.286],    # haematoxylin
                [0.072, 0.990, 0.105],    # eosin
                [0.268, 0.570, 0.776]],   # residuum
               dtype=np.float64)
_HE_INV = np.linalg.inv(_HE)


def load_wsi_section(path, max_pixels: int = 4_000_000) -> tuple[np.ndarray | None, str]:
    """Load one whole-slide image as an RGB uint8 array (downsampled if huge)."""
    from PIL import Image
    p = Path(path)
    if not p.exists():
        return None, f'wsi not found: {p}'
    try:
        Image.MAX_IMAGE_PIXELS = None
        with Image.open(p) as im:
            im = im.convert('RGB')
            w, h = im.size
            scale = min(1.0, math.sqrt(max_pixels / float(w * h)))
            if scale < 1.0:
                im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))))
            return np.asarray(im, dtype=np.uint8), 'ok'
    except Exception as e:
        return None, f'{type(e).__name__}: {e}'


def stain_deconvolve(rgb: np.ndarray) -> np.ndarray:
    """Return (H, W, 3) optical-density deconvolution: channels are H, E, residuum."""
    x = np.asarray(rgb, dtype=np.float64) / 255.0
    od = -np.log10(np.clip(x, 1e-3, 1.0))
    flat = od.reshape(-1, 3)
    stains = flat @ _HE_INV
    return stains.reshape(rgb.shape)


def classify_wsi(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Classical H&E -> tissue-class baseline.

    Returns (classes, confidence, stain). Adipose/lumen are unstained; dense
    haematoxylin marks epithelium; eosin-dominant regions are collagenous stroma;
    eosin-high but nucleus-poor regions are scored as necrosis with LOW confidence
    because H&E cannot separate necrosis from dense collagen reliably.
    """
    stains = stain_deconvolve(rgb)
    h = stains[..., 0]
    e = stains[..., 1]
    h = np.clip(h / max(np.percentile(h, 99), 1e-6), 0.0, 1.5)
    e = np.clip(e / max(np.percentile(e, 99), 1e-6), 0.0, 1.5)

    classes = np.full(h.shape, CLASS_ADIPOSE, dtype=np.uint8)
    conf = np.zeros(h.shape, dtype=np.float32)

    stroma = e > 0.45
    classes[stroma] = CLASS_FIBROUS
    conf[stroma] = 0.5

    epithelium = h > 0.40
    classes[epithelium] = CLASS_TUMOUR
    conf[epithelium] = np.clip((h[epithelium] - 0.40) / 0.6, 0.2, 0.9).astype(np.float32)

    # nucleus-poor, densely eosinophilic -> necrosis candidate (low confidence)
    necrosis = (e > 0.70) & (h < 0.18)
    classes[necrosis] = CLASS_NECROTIC
    conf[necrosis] = 0.25

    # smooth the class map to suppress per-pixel noise
    classes = ndimage.median_filter(classes, size=5)
    conf = ndimage.uniform_filter(conf, size=5)
    return classes, conf.astype(np.float32), stains


def load_wsi_sections(paths, z_spacing_mm: float = 0.004) -> tuple[list[dict] | None, str]:
    """Load serial WSI sections in slide order.

    ``z_spacing_mm`` defaults to 4 µm (a typical serial-section step) and is only
    used when the caller cannot supply real block spacing.
    """
    if not paths:
        return None, 'no wsi paths given'
    out = []
    for i, p in enumerate(paths):
        rgb, reason = load_wsi_section(p)
        if rgb is None:
            return None, f'section {p}: {reason}'
        classes, conf, stains = classify_wsi(rgb)
        out.append({'index': i, 'path': str(p), 'rgb': rgb, 'classes': classes,
                    'confidence': conf, 'stains': stains, 'z_mm': i * z_spacing_mm})
    return out, 'ok'
