"""Co-registration boundary condition: WSI tiles occupy the MRI's physical space.

The MRI volumes are (32, 64, 64) at 1 mm spacing, i.e. a **64 x 64 mm** in-plane
field of view.  At the canonical 0.50 um/px a full slide is 128,000^2 px (16
gigapixels), so a slide cannot be materialised as one image — it is a **virtual
mosaic**.  This module defines the shared coordinate frame:

    MRI voxel  <->  millimetres  <->  slide pixel  <->  tile (i, j)

Every generated tile is therefore addressable in the MRI's space, and the slide
"occupies the same space" by construction rather than by assertion.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

CANONICAL_MPP_UM = 0.50          # microns per pixel, corpus contract
MRI_SPACING_MM = (1.0, 1.0, 1.0)  # toy MRI volumes are unit-spaced
TILE_PX = 512


@dataclass
class SpaceFrame:
    """Maps MRI voxels to millimetres and to slide tile coordinates."""
    shape: tuple = (32, 64, 64)
    spacing_mm: tuple = MRI_SPACING_MM
    mpp_um: float = CANONICAL_MPP_UM
    tile_px: int = TILE_PX

    @property
    def extent_mm(self):
        """Physical size of the MRI volume (x, y, z) in millimetres."""
        d, h, w = self.shape
        sx, sy, sz = self.spacing_mm
        return (w * sx, h * sy, d * sz)

    @property
    def tile_mm(self):
        """Edge length of one slide tile in millimetres."""
        return self.tile_px * self.mpp_um / 1000.0

    @property
    def grid(self):
        """Number of tiles across the MRI FOV (nx, ny)."""
        ex, ey, _ = self.extent_mm
        return (int(np.ceil(ex / self.tile_mm)), int(np.ceil(ey / self.tile_mm)))

    @property
    def n_tiles(self):
        nx, ny = self.grid
        return nx * ny

    def tile_origin_mm(self, i, j):
        """Top-left physical origin (mm) of tile (i, j)."""
        return (i * self.tile_mm, j * self.tile_mm)

    def tile_centre_mm(self, i, j):
        ox, oy = self.tile_origin_mm(i, j)
        h = self.tile_mm / 2.0
        return (ox + h, oy + h)

    def tile_from_mm(self, x_mm, y_mm):
        """Which tile contains a physical point (mm)."""
        return (int(x_mm // self.tile_mm), int(y_mm // self.tile_mm))

    def voxel_from_mm(self, x_mm, y_mm, z_mm):
        """MRI voxel index (i, j, k) containing a physical point."""
        sx, sy, sz = self.spacing_mm
        d, h, w = self.shape
        return (min(d - 1, max(0, int(z_mm / sz))),
                min(h - 1, max(0, int(y_mm / sy))),
                min(w - 1, max(0, int(x_mm / sx))))

    def coverage(self):
        """Fraction of the MRI FOV the tile grid covers exactly."""
        nx, ny = self.grid
        ex, ey, _ = self.extent_mm
        return (nx * self.tile_mm / ex, ny * self.tile_mm / ey)

    def describe(self):
        ex, ey, ez = self.extent_mm
        nx, ny = self.grid
        return {
            'mri_shape': list(self.shape),
            'spacing_mm': list(self.spacing_mm),
            'extent_mm': [round(v, 2) for v in (ex, ey, ez)],
            'tile_px': self.tile_px,
            'mpp_um': self.mpp_um,
            'tile_mm': round(self.tile_mm, 4),
            'grid': [nx, ny],
            'n_tiles': nx * ny,
            'slide_px': [int(round(ex * 1000 / self.mpp_um)), int(round(ey * 1000 / self.mpp_um))],
            'coverage': [round(c, 6) for c in self.coverage()],
            'boundary_condition': 'tile grid spans exactly the MRI in-plane FOV',
        }


def mri_frame(volume_path=None, spacing_mm=None, mpp_um=CANONICAL_MPP_UM):
    """Build a SpaceFrame from an MRI volume file, falling back to the toy default."""
    shape = (32, 64, 64)
    if volume_path:
        try:
            a = np.load(volume_path)
            shape = tuple(a.shape)
        except Exception:
            pass
    return SpaceFrame(shape=shape, spacing_mm=tuple(spacing_mm or MRI_SPACING_MM), mpp_um=mpp_um)


def cond_at_tile(volume, frame: SpaceFrame, i, j, n_class=7):
    """Sample the tissue composition of the MRI voxels covered by tile (i, j).

    Returns a (n_class,) composition vector and the voxel box it was read from.
    ``volume`` is the (D, H, W) uint8 class volume (or an MRI intensity volume,
    which is binned into classes first).
    """
    x_mm, y_mm = frame.tile_origin_mm(i, j)
    x1 = x_mm + frame.tile_mm
    y1 = y_mm + frame.tile_mm
    k0, j0, i0 = frame.voxel_from_mm(x_mm, y_mm, 0)
    k1, j1, i1 = frame.voxel_from_mm(x1, y1, frame.extent_mm[2])
    sl = volume[:, max(j0, 0):max(j1, 1), max(i0, 0):max(i1, 1)]
    if sl.size == 0:
        sl = volume
    counts = np.bincount(sl.ravel().astype(np.int64), minlength=n_class)[:n_class]
    comp = counts.astype(np.float32) / max(counts.sum(), 1)
    return comp, (k0, k1, j0, j1, i0, i1)
