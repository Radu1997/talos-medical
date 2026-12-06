"""SER-threshold tumor volume from DCE-MRI series.

This is a research proxy for functional tumor volume: it thresholds the signal
enhancement ratio and early enhancement, keeps the largest connected component,
and converts voxels to mm3. It is not the central UCSF FTV measurement.
"""
from __future__ import annotations

import math
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pydicom
from scipy import ndimage

SER_THRESHOLD = 0.9
ENHANCEMENT_THRESHOLD = 0.7
MIN_COMPONENT_MM3 = 100.0


def _phase_key(time_text):
    return time_text


def load_phases(path):
    """Return (pre, early, late, voxel_mm3) from a DICOM zip or directory."""
    path = Path(path)
    files = []
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            archive.extractall(path.with_suffix(""))
        files = sorted(path.with_suffix("").glob("*.dcm"))
    else:
        files = sorted(path.glob("*.dcm"))
    groups = defaultdict(list)
    spacing = None
    for item in files:
        dataset = pydicom.dcmread(item)
        groups[str(dataset.AcquisitionTime)].append(dataset)
        if spacing is None:
            spacing = (float(dataset.PixelSpacing[0]), float(dataset.PixelSpacing[1]))
    if len(groups) < 3:
        raise ValueError("need at least three acquisition phases")
    def seconds(text):
        text = str(text).zfill(6)
        return int(text[0:2]) * 3600 + int(text[2:4]) * 60 + int(text[4:6])

    times = sorted(groups, key=seconds)
    clusters = [[times[0]]]
    for previous, current in zip(times, times[1:]):
        if seconds(current) - seconds(previous) > 15:
            clusters.append([current])
        else:
            clusters[-1].append(current)
    if len(clusters) < 2:
        raise ValueError("fewer than two acquisition phases")
    pre_times = clusters[0]
    early_times = clusters[1]
    late_times = [time for cluster in clusters[2:] for time in cluster] or early_times

    def build(datasets):
        by_position = defaultdict(list)
        for dataset in datasets:
            position = round(float(dataset.ImagePositionPatient[0]), 3)
            by_position[position].append(dataset.pixel_array.astype(np.float32))
        positions = sorted(by_position)
        volume = np.stack([np.mean(by_position[position], axis=0) for position in positions])
        spacing_mm = float(np.median(np.diff(positions))) if len(positions) > 1 else 1.0
        return volume, spacing_mm

    def position_map(datasets):
        by_position = defaultdict(list)
        for dataset in datasets:
            position = round(float(dataset.ImagePositionPatient[0]), 3)
            by_position[position].append(dataset.pixel_array.astype(np.float32))
        return {position: np.mean(values, axis=0) for position, values in by_position.items()}

    pre_map = position_map([dataset for time in pre_times for dataset in groups[time]])
    early_map = position_map([dataset for time in early_times for dataset in groups[time]])
    late_map = position_map([dataset for time in late_times for dataset in groups[time]])
    common = sorted(set(pre_map) & set(early_map) & set(late_map))
    if len(common) < 10:
        raise ValueError("fewer than ten common slice positions")
    pre = np.stack([pre_map[p] for p in common])
    early = np.stack([early_map[p] for p in common])
    late = np.stack([late_map[p] for p in common])
    slice_mm = float(np.median(np.diff(common))) if len(common) > 1 else 1.0
    if pre.shape != early.shape or pre.shape != late.shape:
        raise ValueError("phase shapes differ")
    voxel_mm3 = spacing[0] * spacing[1] * slice_mm
    return pre, early, late, voxel_mm3


def ser_volume(pre, early, late, voxel_mm3, ser_threshold=SER_THRESHOLD,
               enhancement_threshold=ENHANCEMENT_THRESHOLD,
               min_component_mm3=MIN_COMPONENT_MM3):
    pre = np.asarray(pre, dtype=np.float32)
    early = np.asarray(early, dtype=np.float32)
    late = np.asarray(late, dtype=np.float32)
    denominator = np.maximum(late - pre, 1e-3)
    ser = (early - pre) / denominator
    enhancement = (early - pre) / np.maximum(pre, 1e-3)
    mask = (ser >= ser_threshold) & (enhancement >= enhancement_threshold) & (pre > 20.0)
    labels, count = ndimage.label(mask)
    if count == 0:
        return {"volume_mm3": 0.0, "largest_component_mm3": 0.0,
                "components": 0, "mask_voxels": 0, "voxel_mm3": float(voxel_mm3)}
    sizes = ndimage.sum(mask, labels, range(1, count + 1)) * voxel_mm3
    return {
        "volume_mm3": float(mask.sum() * voxel_mm3),
        "largest_component_mm3": float(sizes.max()),
        "components": int(count),
        "mask_voxels": int(mask.sum()),
        "voxel_mm3": float(voxel_mm3),
    }


def compute(path):
    return ser_volume(*load_phases(path))
