"""Mechanistic toy spatial transcriptomics on existing synthetic 3D MRI.

The image and tumour mask are inputs, never generated here. A finite-volume
reaction--diffusion solver supplies oxygen and an optional, explicitly fictional
therapy-exposure field. Biochemical programs then modulate negative-binomial RNA
counts at sparse voxel coordinates. Parameters are illustrative, not fitted to
human tissue or a drug. No output is an observed transcriptome or clinical result.

AlphaGenome inputs must be explicit signed, gene-linked log2 effects. Unsigned
RNA-track distances remain provenance only. Boltz confidence can shrink a
separately declared expression hypothesis, never create one from a structure.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
import re
from typing import Iterable

import numpy as np

from onkorag.imaging.spatial_counts import MARKERS

SCHEMA = "talos.cbioportal-mechanistic-spatial.v1"
MODEL_VERSION = "finite-volume-transport-transcription/v1"
PROGRAM_GENES = {
    "hypoxia": ("VEGFA",),
    "glycolysis": ("SLC2A1", "LDHA", "PGK1"),
    "proliferation": ("MKI67", "TOP2A", "CCNB1"),
    "dna_repair": ("BRCA1", "RAD51"),
    "efflux": ("ABCB1", "ABCC1"),
}
GENE_PANEL = tuple(sorted({gene for panel in MARKERS.values() for gene in panel} |
                          {gene for panel in PROGRAM_GENES.values() for gene in panel}))
COMPARTMENTS = ("normal", "tumour", "necrotic", "fibroblast", "immune", "endothelial")


@dataclass(frozen=True)
class TransportParameters:
    """Illustrative isotropic-voxel transport parameters, not physiological fits."""

    voxel_size_um: float = 100.0
    oxygen_diffusivity_um2_s: float = 1500.0
    drug_diffusivity_um2_s: float = 300.0
    ecm_resistance: float = 1.4
    vascular_exchange_per_s: float = 0.04
    oxygen_consumption_per_s: float = 0.025
    oxygen_half_saturation: float = 0.06
    drug_exchange_per_s: float = 0.02
    drug_clearance_per_s: float = 0.001
    drug_uptake_per_s: float = 0.008
    drug_half_saturation_umol_l: float = 0.1
    arterial_oxygen: float = 1.0
    scenario_drug_umol_l: float = 1.0
    steps: int = 400

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if name == "steps":
                if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                    raise ValueError("steps must be a positive integer")
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(name + " must be finite")
        for name in (
            "voxel_size_um", "oxygen_diffusivity_um2_s", "drug_diffusivity_um2_s",
            "vascular_exchange_per_s", "oxygen_consumption_per_s", "oxygen_half_saturation",
            "drug_exchange_per_s", "drug_half_saturation_umol_l", "arterial_oxygen",
            "scenario_drug_umol_l",
        ):
            if getattr(self, name) <= 0:
                raise ValueError(name + " must be positive")
        if self.ecm_resistance < 0 or self.drug_clearance_per_s < 0 or self.drug_uptake_per_s < 0:
            raise ValueError("ECM resistance, clearance and uptake cannot be negative")


def _array(value, name: str, shape=None) -> np.ndarray:
    array = np.asarray(value, dtype=np.float64)
    if array.ndim != 3 or not array.size or not np.isfinite(array).all():
        raise ValueError(name + " must be a nonempty finite 3D array")
    if shape is not None and array.shape != shape:
        raise ValueError(name + " has inconsistent geometry")
    return array


def validate_volume_and_mask(volume, tumour_mask) -> tuple[np.ndarray, np.ndarray]:
    """Validate VAE intensity and its independent binary tumour boundary."""
    volume = _array(volume, "MRI volume")
    mask = _array(tumour_mask, "tumour mask", volume.shape)
    if np.min(volume) < 0 or np.max(volume) > 1:
        raise ValueError("VAE MRI intensities must be normalized to [0,1]")
    if not np.all((mask == 0) | (mask == 1)):
        raise ValueError("tumour mask must be binary")
    if not 0 < np.count_nonzero(mask) < mask.size:
        raise ValueError("tumour and surrounding tissue must both be present")
    return volume, mask


def _smooth_noise(shape, seed: int) -> np.ndarray:
    """Deterministic band-limited variation, not patient-specific vasculature."""
    rng = np.random.default_rng(seed)
    noise = rng.normal(size=shape)
    frequencies = np.meshgrid(*(np.fft.fftfreq(size) for size in shape), indexing="ij")
    radius_squared = sum(frequency ** 2 for frequency in frequencies)
    smooth = np.fft.ifftn(np.fft.fftn(noise) * np.exp(-radius_squared / 0.012)).real
    smooth -= smooth.mean()
    smooth /= max(float(smooth.std()), 1e-12)
    return smooth


def _dilate(mask: np.ndarray) -> np.ndarray:
    result = mask.copy()
    for axis in range(3):
        before = [slice(None)] * 3
        after = [slice(None)] * 3
        source_before = [slice(None)] * 3
        source_after = [slice(None)] * 3
        before[axis], source_before[axis] = slice(1, None), slice(None, -1)
        after[axis], source_after[axis] = slice(None, -1), slice(1, None)
        result[tuple(before)] |= mask[tuple(source_before)]
        result[tuple(after)] |= mask[tuple(source_after)]
    return result


def derive_tissue_fields(volume, tumour_mask, *, seed: int = 0,
                         parameters: TransportParameters | None = None) -> dict[str, np.ndarray]:
    """Derive ECM and vascular source priors while preserving surrounding tissue."""
    parameters = parameters or TransportParameters()
    volume, tumour = validate_volume_and_mask(volume, tumour_mask)
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**63:
        raise ValueError("seed must be a nonnegative 63-bit integer")
    texture = _smooth_noise(volume.shape, seed)
    rim = _dilate(tumour.astype(bool)) & ~tumour.astype(bool)
    # ECM is a toy structural prior from tumour/rim geometry and image texture.
    ecm = np.clip(0.12 + 0.28 * tumour + 0.48 * rim + 0.06 * texture, 0.02, 0.95)
    # Avascular tumour interiors receive no direct vascular source. Surrounding
    # tissue is retained rather than discarded from the computational domain.
    vascular = np.clip((1 - tumour) * (0.055 + 0.022 * texture) + 0.025 * rim, 0, 0.18)
    return {
        "mri_intensity": volume,
        "tumour_fraction": tumour,
        "rim_fraction": rim.astype(np.float64),
        "ecm_fraction": ecm,
        "vascular_fraction": vascular,
    }


def diffuse_no_flux(concentration, diffusivity, *, voxel_size_um: float,
                    dt_s: float) -> np.ndarray:
    """Take one conservative explicit finite-volume step with zero exterior flux.

    Face diffusivity is the harmonic mean. No periodic wrapping or boundary sink
    is used; every internal face flux has equal and opposite cell updates.
    """
    concentration = _array(concentration, "concentration")
    diffusivity = _array(diffusivity, "diffusivity", concentration.shape)
    if np.any(concentration < 0) or np.any(diffusivity < 0):
        raise ValueError("concentration and diffusivity must be nonnegative")
    if not math.isfinite(voxel_size_um) or voxel_size_um <= 0 or not math.isfinite(dt_s) or dt_s <= 0:
        raise ValueError("voxel size and time step must be positive")
    update = np.zeros_like(concentration)
    for axis in range(3):
        left = [slice(None)] * 3
        right = [slice(None)] * 3
        left[axis], right[axis] = slice(None, -1), slice(1, None)
        left, right = tuple(left), tuple(right)
        c_left, c_right = concentration[left], concentration[right]
        d_left, d_right = diffusivity[left], diffusivity[right]
        conductance = np.divide(2 * d_left * d_right, d_left + d_right,
                                out=np.zeros_like(c_left), where=(d_left + d_right) > 0)
        flux = conductance * (c_right - c_left) / (voxel_size_um ** 2)
        update[left] += flux
        update[right] -= flux
    return concentration + dt_s * update


def _validate_tissue(tissue: dict[str, np.ndarray]) -> tuple[np.ndarray, ...]:
    required = ("mri_intensity", "tumour_fraction", "rim_fraction", "ecm_fraction", "vascular_fraction")
    if not isinstance(tissue, dict) or any(name not in tissue for name in required):
        raise ValueError("incomplete tissue fields")
    arrays = tuple(_array(tissue[name], name) for name in required)
    shape = arrays[0].shape
    if any(array.shape != shape for array in arrays):
        raise ValueError("tissue fields must share one 3D shape")
    for name, array in zip(required, arrays):
        if np.min(array) < 0 or np.max(array) > 1:
            raise ValueError(name + " must be a fraction in [0,1]")
    return arrays


def stable_time_step(tissue: dict[str, np.ndarray], parameters: TransportParameters,
                     *, drug_exposed: bool = False) -> float:
    """Bound explicit diffusion and reaction steps without clipping instability."""
    _, tumour, _, ecm, vascular = _validate_tissue(tissue)
    diffusivity_max = max(parameters.oxygen_diffusivity_um2_s,
                          parameters.drug_diffusivity_um2_s if drug_exposed else 0.0)
    diffusion = 0.12 * parameters.voxel_size_um ** 2 / diffusivity_max
    oxygen_rate = (parameters.vascular_exchange_per_s * float(vascular.max()) +
                   parameters.oxygen_consumption_per_s * (1 + tumour.max()) /
                   parameters.oxygen_half_saturation)
    reaction = oxygen_rate
    if drug_exposed:
        reaction = max(reaction, parameters.drug_exchange_per_s * float(vascular.max()) +
                       parameters.drug_clearance_per_s + parameters.drug_uptake_per_s /
                       parameters.drug_half_saturation_umol_l)
    return min(diffusion, 0.2 / reaction)


def _solve_species(initial, diffusivity, source_exchange, consumption_max, half_saturation,
                   supply, clearance, parameters, steps, dt_s) -> np.ndarray:
    concentration = np.array(initial, dtype=np.float64, copy=True)
    for _ in range(steps):
        concentration = diffuse_no_flux(concentration, diffusivity,
                                       voxel_size_um=parameters.voxel_size_um, dt_s=dt_s)
        uptake = consumption_max * concentration / (half_saturation + concentration)
        concentration += dt_s * (source_exchange * (supply - concentration) - uptake -
                                 clearance * concentration)
        if not np.isfinite(concentration).all() or concentration.min() < -1e-9:
            raise RuntimeError("transport integration became negative or non-finite; reduce dt_s")
        concentration = np.maximum(concentration, 0.0)
        if concentration.max() > supply + 1e-8:
            raise RuntimeError("transport concentration exceeded its supply bound")
    return concentration.astype(np.float32)


def solve_transport(tissue: dict[str, np.ndarray], parameters: TransportParameters | None = None,
                    *, drug_exposed: bool = False, steps: int | None = None,
                    dt_s: float | None = None) -> dict[str, np.ndarray | float | int | bool]:
    """Solve transient oxygen and optional generic therapy transport.

    dC/dt = div(D(ECM) grad C) + k*v*(Csupply-C) - Vmax*tissue*C/(Km+C).
    The outer boundary has zero flux. Oxygen starts with a tumour-associated
    depletion prior; drug starts at zero and is enabled only for a toy scenario.
    """
    parameters = parameters or TransportParameters()
    _, tumour, _, ecm, vascular = _validate_tissue(tissue)
    if isinstance(drug_exposed, bool) is False:
        raise ValueError("drug_exposed must be boolean")
    steps = parameters.steps if steps is None else steps
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
        raise ValueError("steps must be a positive integer")
    stable_dt = stable_time_step(tissue, parameters, drug_exposed=drug_exposed)
    dt_s = stable_dt if dt_s is None else dt_s
    if not isinstance(dt_s, (int, float)) or isinstance(dt_s, bool) or not math.isfinite(dt_s):
        raise ValueError("dt_s must be finite")
    if not 0 < dt_s <= stable_dt:
        raise ValueError(f"dt_s must be in (0, {stable_dt}] for this explicit solver")
    resistance = np.exp(-parameters.ecm_resistance * ecm)
    oxygen_diffusivity = parameters.oxygen_diffusivity_um2_s * resistance
    oxygen_consumption = parameters.oxygen_consumption_per_s * (0.35 + 1.3 * tumour)
    oxygen = _solve_species(
        parameters.arterial_oxygen * (1 - 0.35 * tumour), oxygen_diffusivity,
        parameters.vascular_exchange_per_s * vascular, oxygen_consumption,
        parameters.oxygen_half_saturation, parameters.arterial_oxygen, 0.0,
        parameters, steps, dt_s,
    )
    drug = np.zeros_like(oxygen)
    if drug_exposed:
        drug = _solve_species(
            drug, parameters.drug_diffusivity_um2_s * resistance,
            parameters.drug_exchange_per_s * vascular,
            parameters.drug_uptake_per_s * (0.3 + tumour),
            parameters.drug_half_saturation_umol_l, parameters.scenario_drug_umol_l,
            parameters.drug_clearance_per_s, parameters, steps, dt_s,
        )
    return {
        "oxygen": oxygen, "drug": drug, "drug_exposed": drug_exposed,
        "dt_s": float(dt_s), "steps": steps, "simulated_seconds": float(dt_s * steps),
        "oxygen_units": "arterial_oxygen_normalized_1",
        "drug_units": "umol/L_toy_scenario",
    }


def _genes(genes: Iterable[str]) -> tuple[str, ...]:
    genes = tuple(genes)
    if not genes or len(set(genes)) != len(genes) or any(
            not isinstance(gene, str) or not re.fullmatch(r"[A-Z0-9]+", gene) for gene in genes):
        raise ValueError("genes must be unique valid symbols")
    return genes


def _evidence_effect(records, genes, *, structural: bool) -> tuple[np.ndarray, list[dict]]:
    effects = np.zeros(len(genes), dtype=np.float64)
    indices = {gene: index for index, gene in enumerate(genes)}
    audit = []
    for position, record in enumerate(records or ()):
        if not isinstance(record, dict) or record.get("gene") not in indices:
            audit.append({"record": position, "accepted": False, "reason": "missing_or_unmatched_gene"})
            continue
        gene = record["gene"]
        evidence_id = record.get("evidence_id")
        if not isinstance(evidence_id, str) or not evidence_id:
            audit.append({"record": position, "gene": gene, "accepted": False,
                          "reason": "evidence_reference_required"})
            continue
        if structural:
            confidence = record.get("confidence")
            prior = record.get("prior_log2_effect")
            if record.get("prior_kind") != "declared_expression_hypothesis" or not isinstance(
                    prior, (int, float)) or isinstance(prior, bool) or not math.isfinite(prior):
                audit.append({"record": position, "gene": gene, "evidence_id": evidence_id,
                              "accepted": False,
                              "reason": "structure_confidence_without_declared_expression_prior"})
                continue
            if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not math.isfinite(
                    confidence) or not 0 <= confidence <= 1:
                raise ValueError("structural hypothesis confidence must be in [0,1]")
            effect = float(np.clip(prior, -2, 2)) * confidence
            kind = "confidence_shrunk_declared_expression_hypothesis"
        else:
            value = record.get("value")
            if record.get("effect_type") != "signed_log2_fold_change":
                audit.append({"record": position, "gene": gene, "evidence_id": evidence_id,
                              "accepted": False, "reason": "unsigned_or_unsupported_effect_direction"})
                continue
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
                raise ValueError("signed regulatory effects must be finite numbers")
            effect = float(np.clip(value, -2, 2))
            kind = "signed_gene_linked_regulatory_effect"
        effects[indices[gene]] += effect
        audit.append({"record": position, "gene": gene, "evidence_id": evidence_id,
                      "accepted": True, "kind": kind, "applied_log2_effect": effect,
                      "observed_expression": False})
    return effects, audit


def regulatory_log2_effects(records, genes) -> tuple[np.ndarray, list[dict]]:
    """Ignore magnitude-only scores; accept only explicit signed gene effects."""
    return _evidence_effect(records, _genes(genes), structural=False)


def structural_log2_effects(records, genes) -> tuple[np.ndarray, list[dict]]:
    """Shrink a declared expression hypothesis by structure confidence, never infer it."""
    return _evidence_effect(records, _genes(genes), structural=True)


def biochemical_programs(tissue, oxygen, drug, *, progression_fraction: float = 0.0):
    """Return explicit toy hypoxia, growth, repair and exposure programs."""
    _, tumour, _, _, _ = _validate_tissue(tissue)
    oxygen = _array(oxygen, "oxygen", tumour.shape)
    drug = _array(drug, "drug", tumour.shape)
    if np.any(oxygen < 0) or np.any(drug < 0):
        raise ValueError("oxygen and drug concentrations must be nonnegative")
    if not isinstance(progression_fraction, (int, float)) or isinstance(
            progression_fraction, bool) or not math.isfinite(progression_fraction) or not 0 <= progression_fraction <= 1:
        raise ValueError("progression_fraction must be in [0,1]")
    necrotic = tumour * np.clip((0.20 - oxygen) / 0.20, 0, 1)
    if "necrotic_fraction_prior" in tissue:
        prior = _array(tissue["necrotic_fraction_prior"], "necrotic fraction prior", tumour.shape)
        if np.any((prior < 0) | (prior > 1)):
            raise ValueError("necrotic fraction prior must be in [0,1]")
        necrotic = np.maximum(necrotic, prior)
    viable = tumour * (1 - necrotic)
    # The response has a defined low-oxygen onset and is exactly zero at the
    # normalized arterial level. Necrosis reduces the responding viable fraction.
    hypoxia = viable * np.clip((0.50 - oxygen) / 0.50, 0, 1)
    # Modulate the hypoxia-linked component, not a fixed basal glycolytic rate;
    # otherwise normoxic tissue could appear more glycolytic than hypoxic tissue.
    glycolysis = viable * hypoxia
    proliferation = viable * (0.25 + 0.75 * progression_fraction) * (1 - 0.65 * hypoxia)
    repair = viable * (0.20 + 0.80 * progression_fraction) * (1 - 0.40 * hypoxia)
    efflux = viable * (1 - np.exp(-drug / 0.10))
    return {
        "necrotic_fraction": necrotic, "hypoxia": hypoxia, "glycolysis": glycolysis,
        "proliferation": proliferation, "dna_repair": repair, "efflux": efflux,
    }


def biochemical_log2_changes(tissue, transport, *, genes=GENE_PANEL,
                             progression_fraction: float = 0.0,
                             baseline_log2_expression=None, spatial_priors=None,
                             regulatory_effects=(), structural_hypotheses=()):
    """Couple transport, synthetic bulk RNA and typed evidence to log2 expression."""
    genes = _genes(genes)
    _, tumour, rim, ecm, vascular = _validate_tissue(tissue)
    oxygen, drug = _array(transport["oxygen"], "oxygen", tumour.shape), _array(
        transport["drug"], "drug", tumour.shape)
    programs = biochemical_programs(tissue, oxygen, drug, progression_fraction=progression_fraction)
    regulatory, regulatory_audit = regulatory_log2_effects(regulatory_effects, genes)
    structural, structural_audit = structural_log2_effects(structural_hypotheses, genes)
    evidence = np.clip(regulatory + structural, -4, 4)
    if baseline_log2_expression is None:
        baseline = np.zeros(len(genes), dtype=np.float32)
    else:
        baseline = np.asarray(baseline_log2_expression, dtype=np.float32)
        if baseline.shape != (len(genes),) or not np.isfinite(baseline).all():
            raise ValueError("baseline log2 expression must be finite and match the gene panel")
        baseline = np.clip(baseline, -4, 4)
    spatial_priors = spatial_priors or {}
    if not isinstance(spatial_priors, dict) or any(gene not in genes for gene in spatial_priors):
        raise ValueError("spatial reference genes must belong to the selected panel")
    changes = np.zeros((len(genes), *tumour.shape), dtype=np.float32)
    normal = np.maximum(1 - tumour - rim, 0)
    immune = np.clip(0.03 + 0.45 * rim + 0.25 * programs["hypoxia"], 0, 1)
    compartments = {
        "adipose": normal * (1 - ecm), "fibroblast": ecm,
        "luminal_epithelial": normal + 0.35 * tumour,
        "basal_myoepithelial": normal, "endothelial": np.clip(vascular * 5, 0, 1),
        "immune": immune, "tumour": tumour, "necrotic": programs["necrotic_fraction"],
    }
    for index, gene in enumerate(genes):
        field = changes[index]
        for cell_type, panel in MARKERS.items():
            if gene in panel:
                field += np.log2(0.10 + 1.90 * compartments[cell_type]).astype(np.float32)
        if gene in PROGRAM_GENES["hypoxia"]:
            field += 2.4 * programs["hypoxia"]
        if gene in PROGRAM_GENES["glycolysis"]:
            field += 2.0 * programs["glycolysis"]
        if gene in PROGRAM_GENES["proliferation"]:
            field += 1.4 * programs["proliferation"] - 1.2 * programs["hypoxia"]
        if gene in PROGRAM_GENES["dna_repair"]:
            field += 0.8 * programs["dna_repair"] - 0.3 * programs["hypoxia"]
        if gene in PROGRAM_GENES["efflux"]:
            field += 1.2 * programs["efflux"]
        if gene in spatial_priors:
            prior = spatial_priors[gene]
            if isinstance(prior, bool) or not isinstance(prior, (int, float)) or not math.isfinite(prior):
                raise ValueError("spatial reference log2 ratios must be finite")
            field += float(prior) * (tumour - ecm)
        field += evidence[index] + baseline[index]
    np.clip(changes, -6, 6, out=changes)
    return {
        "log2_changes": changes, "programs": programs, "baseline_log2_expression": baseline,
        "spatial_reference_genes": sorted(spatial_priors),
        "evidence_audit": regulatory_audit + structural_audit,
        "accepted_regulatory_effects": sum(row["accepted"] for row in regulatory_audit),
        "accepted_structural_hypotheses": sum(row["accepted"] for row in structural_audit),
    }


def _axis_samples(size: int, stride: int) -> np.ndarray:
    if isinstance(stride, bool) or not isinstance(stride, int) or stride < 1:
        raise ValueError("spot strides must be positive integers")
    return np.arange(min(stride // 2, size - 1), size, stride, dtype=np.int16)


def sample_spatial_counts(tissue, transport, log2_changes, *, genes=GENE_PANEL,
                          seed: int, spot_stride=(4, 8, 8), voxel_size_um: float = 100.0,
                          library_size: int = 1200, dispersion: float = 18.0):
    """Observe expression as sparse 3D spots with variable NB-distributed RNA counts."""
    genes = _genes(genes)
    intensity, tumour, _, _, _ = _validate_tissue(tissue)
    changes = np.asarray(log2_changes, dtype=np.float64)
    if changes.shape != (len(genes), *tumour.shape) or not np.isfinite(changes).all():
        raise ValueError("log2 changes must be a finite gene-by-volume array")
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2**63:
        raise ValueError("seed must be a nonnegative 63-bit integer")
    if isinstance(library_size, bool) or not isinstance(library_size, int) or library_size < 1:
        raise ValueError("library_size must be a positive integer")
    if not isinstance(dispersion, (int, float)) or isinstance(dispersion, bool) or not math.isfinite(
            dispersion) or dispersion <= 0:
        raise ValueError("dispersion must be positive")
    if not math.isfinite(voxel_size_um) or voxel_size_um <= 0 or len(spot_stride) != 3:
        raise ValueError("voxel size and three spot strides are required")
    axes = [_axis_samples(size, stride) for size, stride in zip(tumour.shape, spot_stride)]
    coordinates = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
    z, y, x = coordinates.T
    programs = biochemical_programs(tissue, transport["oxygen"], transport["drug"])
    necrotic = programs["necrotic_fraction"][z, y, x]
    rna_integrity = np.clip(1 - 0.85 * necrotic, 0.15, 1)
    expected_library = library_size * (0.85 + 0.30 * intensity[z, y, x]) * rna_integrity
    rates = np.exp2(np.clip(changes[:, z, y, x].T, -8, 8)) + 0.01
    means = rates / rates.sum(axis=1, keepdims=True) * expected_library[:, None]
    rng = np.random.default_rng(seed)
    counts = rng.negative_binomial(dispersion, dispersion / (dispersion + means)).astype(np.uint32)
    compartment_values = np.stack((
        np.maximum(1 - tumour[z, y, x], 0), tumour[z, y, x], necrotic,
        tissue["ecm_fraction"][z, y, x],
        np.clip(0.03 + 0.45 * tissue["rim_fraction"][z, y, x] + 0.25 * programs["hypoxia"][z, y, x], 0, 1),
        np.clip(tissue["vascular_fraction"][z, y, x] * 5, 0, 1),
    ), axis=1)
    return {
        "voxel_zyx": coordinates.astype(np.int16),
        "coordinates_um": ((coordinates + 0.5) * voxel_size_um).astype(np.float32),
        "counts": counts, "library_size": counts.sum(axis=1, dtype=np.uint32),
        "expected_library_size": expected_library.astype(np.float32),
        "rna_integrity": rna_integrity.astype(np.float32),
        "oxygen": np.asarray(transport["oxygen"])[z, y, x].astype(np.float32),
        "drug": np.asarray(transport["drug"])[z, y, x].astype(np.float32),
        "tumour_fraction": tumour[z, y, x].astype(np.float32),
        "necrotic_fraction": necrotic.astype(np.float32),
        "hypoxia": programs["hypoxia"][z, y, x].astype(np.float32),
        "dominant_compartment": np.array(COMPARTMENTS, dtype="U12")[compartment_values.argmax(axis=1)],
        "genes": genes, "observed": False, "clinical_release": False,
    }


def model_contract(parameters: TransportParameters | None = None, *,
                   library_size: int = 1200, dispersion: float = 18.0) -> dict:
    """Return the machine-readable scientific contract saved with every cohort."""
    parameters = parameters or TransportParameters()
    if isinstance(library_size, bool) or not isinstance(library_size, int) or library_size < 1:
        raise ValueError("library_size must be a positive integer")
    if not isinstance(dispersion, (int, float)) or isinstance(dispersion, bool) or not math.isfinite(
            dispersion) or dispersion <= 0:
        raise ValueError("dispersion must be positive")
    return {
        "schema": SCHEMA, "model_version": MODEL_VERSION,
        "transport_equation": "dC/dt=div(D(ECM)grad(C))+k*v*(Csupply-C)-Vmax*tissue*C/(Km+C)",
        "diffusivity": "D(ECM)=D0*exp(-ecm_resistance*ECM); harmonic face means",
        "outer_boundary": "zero_flux_on_all_six_faces",
        "integration": "conservative_explicit_finite_volume_forward_Euler",
        "observation_model": "negative_binomial_with_variable_library_size_and_oxygen_linked_RNA_loss",
        "parameters": asdict(parameters), "gene_panel": list(GENE_PANEL),
        "geometry_priors": {
            "ecm": "clip(0.12+0.28*tumour+0.48*rim+0.06*smooth_noise,0.02,0.95)",
            "vascular": "clip((1-tumour)*(0.055+0.022*smooth_noise)+0.025*rim,0,0.18)",
            "smooth_noise_spectral_decay": 0.012,
            "geometry_seed": "first_60_bits_of_original_MRI_SHA256",
        },
        "biochemical_parameters": {
            "bulk_rna_role": "optional_patient_log2_ratio_to_cohort_median_0.001_pseudocount_clipped_to_4",
            "spatial_reference_role": "optional_tumor_stroma_log2_ratio_multiplied_by_tumour_minus_ECM",
            "necrotic_geometry_role": "optional_necrotic_fraction_prior_combined_with_oxygen_necrosis_by_maximum",
            "necrotic_oxygen_threshold": 0.20,
            "hypoxia_oxygen_onset": 0.50,
            "hypoxia": "viable_tumour*clip((0.50-oxygen)/0.50,0,1)",
            "glycolysis": "viable_tumour*hypoxia",
            "proliferation": "viable_tumour*(0.25+0.75*progression)*(1-0.65*hypoxia)",
            "dna_repair": "viable_tumour*(0.20+0.80*progression)*(1-0.40*hypoxia)",
            "efflux": "viable_tumour*(1-exp(-drug/0.10))",
            "program_log2_gains": {
                "VEGFA_hypoxia": 2.4, "glycolysis": 2.0, "proliferation": 1.4,
                "proliferation_hypoxia": -1.2, "dna_repair": 0.8,
                "dna_repair_hypoxia": -0.3, "efflux": 1.2,
            },
            "marker_model": "sum_log2(0.10+1.90*matching_compartment_fraction)",
            "signed_evidence_saturation_log2": 2.0, "combined_evidence_saturation_log2": 4.0,
            "total_expression_saturation_log2": 6.0,
        },
        "observation_parameters": {
            "base_library_size": library_size, "negative_binomial_dispersion": dispersion,
            "rna_integrity": "clip(1-0.85*necrotic_fraction,0.15,1)",
            "expected_library": "base_library*(0.85+0.30*MRI_intensity)*RNA_integrity",
            "spot_stride_is_saved_in_cohort_manifest": True,
        },
        "parameter_status": "illustrative_toy_assumptions_not_fitted_or_clinically_calibrated",
        "alphagenome_role": "only_explicit_signed_gene_linked_log2_effects_modulate_expression",
        "unsigned_rna_track_magnitude_role": "provenance_only_never_expression_direction",
        "boltz_role": "confidence_shrinks_separately_declared_expression_hypothesis_only",
        "structure_is_not": ["binding_measurement", "kinetic_constant", "causal_transcript_evidence"],
        "therapy_role": "generic_transport_scenario_only_not_administered_therapy_or_dosing",
        "spot_representation": "coarse_3d_voxel_spots_not_a_real_Visium_Xenium_or_CosMx_assay",
        "observed": False, "clinical_release": False,
        "source_mri": "caller_supplied_image_or_tissue_geometry_see_cohort_manifest_for_exact_lineage",
        "no_SYN_cohort_fallback": True,
    }
