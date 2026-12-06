"""Deterministic local MRI volume adapter; no network or DICOM parsing."""

import hashlib
import numpy as np


class MRIVolumeDataset:
    def __init__(self, validated_manifest, split="train", validation_fraction=0.2, seed=17):
        if validated_manifest.get("status") != "ready":
            raise ValueError("licensed MRI corpus is unavailable")
        if split not in {"train", "validation"}:
            raise ValueError("split must be train or validation")
        if not 0 < validation_fraction < 1:
            raise ValueError("validation_fraction must be within zero and one")
        rows = []
        for row in validated_manifest["samples"]:
            score = int(hashlib.sha256(f"{seed}|{row['sha256']}".encode()).hexdigest()[:16], 16) / float(
                16**16
            )
            is_validation = score < validation_fraction
            if (split == "validation") == is_validation:
                rows.append(row)
        self.rows = rows
        self.split = split
        self.dataset_id = validated_manifest["dataset_id"]

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        array = np.load(self.rows[index]["path"], allow_pickle=False)
        if (
            array.ndim != 3
            or min(array.shape) < 8
            or not np.issubdtype(array.dtype, np.number)
            or not np.isfinite(array).all()
        ):
            raise ValueError("MRI volume must be finite numeric 3D data")
        lo, hi = np.percentile(array, [1, 99])
        normalized = (
            np.zeros(array.shape, dtype=np.float32)
            if hi <= lo
            else np.clip((array - lo) / (hi - lo), 0, 1).astype(np.float32)
        )
        return {
            "volume": normalized[None, ...],
            "sample_id": self.rows[index]["sample_id"],
            "source_sha256": self.rows[index]["sha256"],
            "split": self.split,
            "clinical_label": False,
        }
