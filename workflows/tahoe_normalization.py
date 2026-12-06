"""Tahoe balanced-group normalization and its arithmetic audit."""
from __future__ import annotations

import numpy as np
from sklearn.decomposition import PCA

GROUP_SIZE = 20
DEPTH = 1543.0


def balanced_groups(vectors, group_size=GROUP_SIZE):
    """Split cells into balanced groups after a one-dimensional PCA ordering."""
    matrix = np.asarray(vectors, dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[0] < group_size:
        raise ValueError("Need a cells-by-genes matrix with at least one group")
    if not np.isfinite(matrix).all() or (matrix < 0).any():
        raise ValueError("Counts must be finite and nonnegative")
    if np.allclose(matrix.std(axis=0), 0):
        order = np.arange(matrix.shape[0])
    else:
        score = PCA(n_components=1, random_state=0).fit_transform(matrix)[:, 0]
        order = np.argsort(score, kind="stable")
    count = matrix.shape[0] // group_size
    return [matrix[order[i * group_size:(i + 1) * group_size]] for i in range(count)]


def group_profile(group, depth=DEPTH):
    group = np.asarray(group, dtype=np.float64)
    if group.ndim != 2:
        raise ValueError("A group is a cells-by-genes matrix")
    summed = group.sum(axis=0)
    total = float(summed.sum())
    if total <= 0:
        raise ValueError("Zero-depth group")
    return np.log1p(depth * summed / total), total


def audit_controls(expression, genes, gene_metadata_symbols):
    """Check released control profiles against the 1,543 depth claim."""
    matrix = np.asarray(expression, dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[1] != len(genes):
        raise ValueError("Control expression does not match the decoder axis")
    recovered = np.expm1(np.maximum(matrix, 0))
    depths = recovered.sum(axis=1)
    if not np.isfinite(depths).all():
        raise ValueError("Nonfinite reconstructed depth")
    return {
        "profiles": int(matrix.shape[0]),
        "genes": len(genes),
        "depth_min": float(depths.min()),
        "depth_max": float(depths.max()),
        "depth_mean": float(depths.mean()),
        "depth_tolerance_1e-2": bool(np.all(np.abs(depths - DEPTH) <= 1e-2)),
        "decoder_axis_symbols_in_vocabulary": int(len(set(gene for gene in genes) & set(gene_metadata_symbols))),
        "zero_fraction": float((matrix == 0).mean()),
    }


def audit_groups(seed_vectors):
    """Arithmetic checks on explicitly recorded synthetic groups."""
    groups = balanced_groups(seed_vectors)
    results = []
    for group in groups:
        profile, total = group_profile(group)
        recovered = np.expm1(profile)
        depth = float(recovered.sum())
        results.append({
            "cells": int(group.shape[0]), "total_counts": total,
            "recovered_depth": depth, "depth_error": abs(depth - DEPTH),
            "kept_zeros": int((group.sum(axis=0) == 0).sum()),
            "profile_zeros": int((profile == 0).sum()),
            "finite": bool(np.isfinite(profile).all()),
        })
    return results
