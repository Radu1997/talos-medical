"""Timestamp-matched toy MRI renders for the canonical synthetic cohort.

The image is a nonclinical visualization derived from the exact spatial tissue
grid used by the selected patient timestamp. It is not an acquired MRI, a VAE
reconstruction, or evidence of real patient anatomy.
"""
from __future__ import annotations

import hashlib
import io

import numpy as np
from PIL import Image


_TISSUE_SIGNAL = {
    "adipose": 0.58,
    "fibrous": 0.40,
    "glandular": 0.50,
    "tumour": 0.82,
    "necrotic": 0.18,
    "immune": 0.62,
    "vessel": 0.28,
}


def _resize(array: np.ndarray, size: int) -> np.ndarray:
    image = Image.fromarray(np.asarray(array, dtype=np.float32), mode="F")
    return np.asarray(image.resize((size, size), Image.Resampling.BICUBIC), dtype=np.float32)


def timestamp_mri_png(sample: dict, size: int = 512) -> bytes:
    """Render one deterministic PNG aligned to a sample's spatial spot grid."""
    if type(size) is not int or not 128 <= size <= 1024:
        raise ValueError("MRI render size must be between 128 and 1024")
    spots = sample.get("spots") if isinstance(sample, dict) else None
    patient = sample.get("patient") if isinstance(sample, dict) else None
    day = sample.get("day") if isinstance(sample, dict) else None
    if not isinstance(patient, str) or not patient or type(day) is not int or not spots:
        raise ValueError("A spatial patient timestamp is required")

    coordinates = [(spot.get("row"), spot.get("column")) for spot in spots]
    if any(type(row) is not int or type(column) is not int or row < 0 or column < 0
           for row, column in coordinates):
        raise ValueError("Nonnegative integer spot coordinates are required")
    rows = max(row for row, _ in coordinates) + 1
    columns = max(column for _, column in coordinates) + 1
    if len(set(coordinates)) != rows * columns or set(coordinates) != {
        (row, column) for row in range(rows) for column in range(columns)
    }:
        raise ValueError("A complete, unique spatial grid is required")

    signal_grid = np.zeros((rows, columns), dtype=np.float32)
    tumour_grid = np.zeros_like(signal_grid)
    for spot, (row, column) in zip(spots, coordinates):
        tissue = spot.get("tissue_class")
        if tissue not in _TISSUE_SIGNAL:
            raise ValueError("Unknown spatial tissue class")
        signal_grid[row, column] = _TISSUE_SIGNAL[tissue]
        tumour_grid[row, column] = float(tissue in {"tumour", "necrotic"})

    seed = int.from_bytes(hashlib.sha256(f"{patient}|{day}|toy-mri".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    coarse = _resize(rng.normal(0, 1, (16, 16)).astype(np.float32), size)
    fine = rng.normal(0, 0.018, (size, size)).astype(np.float32)
    yy, xx = np.mgrid[-1:1:complex(size), -1:1:complex(size)].astype(np.float32)
    body = ((xx / 0.90) ** 2 + (yy / 0.94) ** 2) <= 1.0

    tissue = _resize(signal_grid, size)
    tumour = np.clip(_resize(tumour_grid, size), 0, 1)
    texture = 0.055 * coarse + fine
    image = 0.025 + body * (0.86 * tissue + texture + 0.08 * tumour)
    image = np.clip(image, 0, 1)
    pixels = Image.fromarray(np.rint(image * 255).astype(np.uint8), mode="L")
    output = io.BytesIO()
    pixels.save(output, format="PNG", optimize=True)
    return output.getvalue()
