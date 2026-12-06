"""Tissue composition and modelled drug exposure from volumetric segmentation.

Converts per-class voxel counts into volume fractions, perfusion- and
diffusion-weighted exposure factors, and a local inhibitor concentration. The
result is a modelled exposure, never a measured concentration, and it does not
change K_I or k_inact.
"""
from onkorag.core.numbers import positive_number as _positive
import math

from onkorag.imaging.breast_tissue_properties import TISSUE_ORDER, TISSUE_PROPERTIES

REFERENCE_DIFFUSION = 1.2e-3  # vessel value, mm2/s


def build_tissue_context(counts):
    """Return volume fractions and weighted properties for a segmentation."""
    if not isinstance(counts, dict) or not counts:
        raise ValueError("counts must be a non-empty dict")
    total = 0
    cleaned = {}
    for key, value in counts.items():
        if key not in TISSUE_ORDER:
            raise ValueError("unknown tissue class: " + str(key))
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("voxel counts must be non-negative integers")
        cleaned[key] = value
        total += value
    if total <= 0:
        raise ValueError("total voxel count must be positive")

    fractions = {key: cleaned.get(key, 0) / total for key in TISSUE_ORDER}
    perfusion = sum(fractions[key] * TISSUE_PROPERTIES[key].perfusion for key in TISSUE_ORDER)
    diffusion = sum(fractions[key] * TISSUE_PROPERTIES[key].diffusion_mm2_s for key in TISSUE_ORDER)
    conductivity = sum(fractions[key] * TISSUE_PROPERTIES[key].conductivity_s_m for key in TISSUE_ORDER)
    return {
        "status": "computed",
        "voxels": total,
        "fractions": fractions,
        "perfusion": perfusion,
        "diffusion_mm2_s": diffusion,
        "conductivity_s_m": conductivity,
        "conductivity_frequency_hz": 1_000_000,
        "tumour_fraction": fractions["tumour"],
        "necrotic_fraction": fractions["necrotic"],
        "scope": "modelled_tissue_context; reference properties, not patient measurements",
    }


def exposure_factor(context, reference_diffusion=REFERENCE_DIFFUSION):
    """Perfusion- and diffusion-weighted factor in [0.01, 1]."""
    if not isinstance(context, dict) or "fractions" not in context:
        raise ValueError("context must come from build_tissue_context")
    reference_diffusion = _positive(reference_diffusion, "reference_diffusion")
    total = 0.0
    for key in TISSUE_ORDER:
        fraction = context["fractions"].get(key, 0.0)
        properties = TISSUE_PROPERTIES[key]
        penetration = min(1.0, properties.diffusion_mm2_s / reference_diffusion)
        total += fraction * properties.perfusion * penetration
    return max(0.01, min(1.0, total))


def local_concentration(nominal_M, factor):
    """Modelled local inhibitor concentration (M)."""
    nominal_M = _positive(nominal_M, "nominal_M")
    if isinstance(factor, bool) or not isinstance(factor, (int, float)):
        raise ValueError("factor must be a number")
    if not math.isfinite(factor) or not 0 < factor <= 1:
        raise ValueError("factor must be finite and in (0, 1]")
    return nominal_M * float(factor)


def build_exposure(counts, nominal_M):
    """Return a complete modelled-exposure block for the covalent stack."""
    context = build_tissue_context(counts)
    factor = exposure_factor(context)
    local = local_concentration(nominal_M, factor)
    return {
        "status": "modelled",
        "exposure_factor": factor,
        "nominal_inhibitor_M": nominal_M,
        "local_inhibitor_M": local,
        "tissue_context": context,
        "scope": "modelled_exposure; not a measured concentration and not used for K_I or k_inact",
    }
