"""Native-resolution tissue-derived toy MRI for the active synthetic cohort.

The tissue geometry is generated at its native resolution, not recovered by
sharpening a low-resolution PNG. Spatial spots can be pooled from that same
geometry. No acquired MRI, VAE reconstruction or patient anatomy is claimed.
"""
from __future__ import annotations

import hashlib
import io
import math
import re

import numpy as np
from PIL import Image

from onkorag.imaging.synthetic_mri import _resize, _TISSUE_SIGNAL
from onkorag.imaging.synthetic_spatial import CELL_TYPES, generate_spatial

NATIVE_GEOMETRY_SIZE = 256
SPOT_GRID_SIZE = 16


def _seed(patient: str) -> int:
    return int(hashlib.sha256(("spatial-geometry|" + patient).encode()).hexdigest()[:16], 16)


def native_geometry(patient: str, geometry_growth: float, *, size: int = NATIVE_GEOMETRY_SIZE):
    """Build deterministic native tissue geometry from cohort identity and FTV growth."""
    if not isinstance(patient, str) or not re.fullmatch(r"SYN-[0-9]{5}", patient):
        raise ValueError("invalid active-cohort patient")
    if (isinstance(geometry_growth, bool) or not isinstance(geometry_growth, (int, float))
            or not math.isfinite(geometry_growth) or geometry_growth < 0):
        raise ValueError("geometry growth must be finite and nonnegative")
    if type(size) is not int or size < SPOT_GRID_SIZE or size % SPOT_GRID_SIZE:
        raise ValueError("native geometry must be a multiple of the 16x16 spatial grid")
    return generate_spatial([], size=size, seed=_seed(patient), growth=float(geometry_growth))


def pool_geometry(geometry, *, size: int = SPOT_GRID_SIZE):
    """Pool native cell fractions into spatial spots without changing coordinates."""
    if type(size) is not int or size < 1:
        raise ValueError("spatial grid size must be positive")
    composition = geometry.get("composition") if isinstance(geometry, dict) else None
    if not isinstance(composition, dict) or set(composition) != set(CELL_TYPES):
        raise ValueError("native cell fractions are incomplete")
    pooled = {}
    native_size = None
    for name in CELL_TYPES:
        field = np.asarray(composition[name], dtype=np.float64)
        if field.ndim != 2 or field.shape[0] != field.shape[1] or not np.isfinite(field).all() or np.any(field < 0):
            raise ValueError("native cell fractions must be finite nonnegative square matrices")
        native_size = field.shape[0] if native_size is None else native_size
        if field.shape != (native_size, native_size) or native_size % size:
            raise ValueError("native geometry is not divisible by the spatial grid")
        factor = native_size // size
        pooled[name] = field.reshape(size, factor, size, factor).mean(axis=(1, 3))
    total = np.sum(np.stack(list(pooled.values())), axis=0)
    if not np.allclose(total, 1, atol=1e-6):
        raise ValueError("native cell fractions must sum to one")
    return {**geometry, "composition": pooled, "size": size, "native_size": native_size,
            "pooling": "mean_cell_fractions_per_spot"}


def native_tissue_mri_png(sample: dict, *, size: int = 512, geometry=None) -> bytes:
    """Render the native tissue fractions, including surrounding tissue, as a toy MRI."""
    if type(size) is not int or not 128 <= size <= 1024:
        raise ValueError("MRI render size must be between 128 and 1024")
    if not isinstance(sample, dict) or not isinstance(sample.get("patient"), str) or type(sample.get("day")) is not int:
        raise ValueError("a native patient timestamp is required")
    native_size = sample.get("native_geometry_size", NATIVE_GEOMETRY_SIZE)
    if geometry is None:
        geometry = native_geometry(sample["patient"], sample.get("geometry_growth"), size=native_size)
    composition = geometry.get("composition", {})
    if set(composition) != set(CELL_TYPES):
        raise ValueError("native cell fractions are incomplete")
    arrays = [np.asarray(composition[name], dtype=np.float64) for name in CELL_TYPES]
    if any(field.ndim != 2 or field.shape != arrays[0].shape or not np.isfinite(field).all() or np.any(field < 0)
           for field in arrays):
        raise ValueError("invalid native MRI tissue fractions")
    if arrays[0].shape[0] != native_size or arrays[0].shape[0] < SPOT_GRID_SIZE:
        raise ValueError("sample and native MRI geometry sizes differ")
    signal = np.zeros(arrays[0].shape, dtype=np.float64)
    for name, field in zip(CELL_TYPES, arrays):
        signal += field * _TISSUE_SIGNAL[CELL_TYPES[name][2]]
    tumour = arrays[list(CELL_TYPES).index("tumour")] + arrays[list(CELL_TYPES).index("necrotic")]
    seed = int.from_bytes(hashlib.sha256(
        f"{sample['patient']}|{sample['day']}|native-tissue-mri".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    coarse = _resize(rng.normal(0, 1, (max(8, native_size // 8),) * 2).astype(np.float32), native_size)
    fine = rng.normal(0, 0.012, (native_size, native_size)).astype(np.float32)
    texture = 0.035 * coarse + fine
    tissue = _resize(signal.astype(np.float32), size)
    tumour_image = np.clip(_resize(tumour.astype(np.float32), size), 0, 1)
    texture = _resize(texture.astype(np.float32), size)
    yy, xx = np.mgrid[-1:1:complex(size), -1:1:complex(size)].astype(np.float32)
    body = ((xx / 0.90) ** 2 + (yy / 0.94) ** 2) <= 1.0
    image = 0.025 + body * (0.90 * tissue + texture + 0.07 * tumour_image)
    pixels = Image.fromarray(np.rint(np.clip(image, 0, 1) * 255).astype(np.uint8), mode="L")
    output = io.BytesIO()
    pixels.save(output, format="PNG", optimize=True)
    return output.getvalue()
