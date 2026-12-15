# onkorag\imaging\spatial_mechanistic.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\imaging\spatial_mechanistic.py](C:/Users/radur/Desktop/onkorag/src/onkorag/imaging/spatial_mechanistic.py)
Source SHA-256: `f044aeb82ca06fe8d0e13d7d7e9852a9137ece7beb6e68ca9c1254d6037bc086`

## Module documentation

Mechanistic toy spatial transcriptomics on existing synthetic 3D MRI.

The image and tumour mask are inputs, never generated here. A finite-volume
reaction--diffusion solver supplies oxygen and an optional, explicitly fictional
therapy-exposure field. Biochemical programs then modulate negative-binomial RNA
counts at sparse voxel coordinates. Parameters are illustrative, not fitted to
human tissue or a drug. No output is an observed transcriptome or clinical result.

AlphaGenome inputs must be explicit signed, gene-linked log2 effects. Unsigned
RNA-track distances remain provenance only. Boltz confidence can shrink a
separately declared expression hypothesis, never create one from a structure.

## TransportParameters

Defined at [onkorag\imaging\spatial_mechanistic.py:39](C:/Users/radur/Desktop/onkorag/src/onkorag/imaging/spatial_mechanistic.py:39).

### Class documentation

Illustrative isotropic-voxel transport parameters, not physiological fits.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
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
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self) -> None
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Iteration: `(name, value)` over `asdict(self).items()`.
- Iteration: `name` over `('voxel_size_um', 'oxygen_diffusivity_um2_s', 'drug_diffusivity_um2_s', 'vascular_exchange_per_s', 'oxygen_consumption_per_s', 'oxygen_half_saturation', 'drug_exchange_per_s', 'drug_half_saturation_umol_l', 'arterial_oxygen', 'scenario_drug_umol_l')`.
- Conditional branch: `self.ecm_resistance < 0 or self.drug_clearance_per_s < 0 or self.drug_uptake_per_s < 0`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('steps must be a positive integer')
raise ValueError(name + ' must be finite')
raise ValueError(name + ' must be positive')
raise ValueError('ECM resistance, clearance and uptake cannot be negative')
```


#### Collaborators and side effects

`ValueError`, `asdict`, `asdict(self).items`, `getattr`, `isinstance`, `math.isfinite`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["TransportParameters"]
  C --> M0["__post_init__"]
```
