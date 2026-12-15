# onkorag\imaging\breast_tissue_properties.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\imaging\breast_tissue_properties.py](C:/Users/radur/Desktop/onkorag/src/onkorag/imaging/breast_tissue_properties.py)
Source SHA-256: `9af7e52ba467f87624dab794cdfdb61f281bf8eba6e1374db79ebeca5cf637a6`

## Module documentation

Biochemical / biophysical properties of breast tissue microenvironments.

Values are literature means with a plausible range, drawn from dielectric
spectroscopy of breast tissues (microwave imaging / electrical impedance
tomography) and elastography.  These are reference ranges for a research
visualisation, NOT patient-specific measurements.

Sources:
- Breast tumour microenvironment composition (Springer, The Mammary TME)
- Deciphering breast cancer: from biology to the clinic (Cell 2023)
- Dielectric properties of breast tissues (Gabriel's dielectric database; IEEE
  electromagnetic field distribution across breast tissue layers)

Field meanings (per voxel):
- conductivity_s_m     : electrical conductivity (Siemens per metre) at ~1 MHz
- resistivity_ohm_m    : 1 / conductivity (bulk electrical resistance)
- permittivity         : relative permittivity (epsilon_r)
- stiffness_kpa        : Young's modulus (elastic stiffness)
- diffusion_mm2_s      : effective diffusivity (transport / drug penetration)
- oxygen_ml_dl         : reference oxygenation (tissue pO2 proxy)
- perfusion            : relative vascular perfusion (0..1)

## TissueProperty

Defined at [onkorag\imaging\breast_tissue_properties.py:27](C:/Users/radur/Desktop/onkorag/src/onkorag/imaging/breast_tissue_properties.py:27).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
label: str
conductivity_s_m: float
permittivity: float
stiffness_kpa: float
diffusion_mm2_s: float
oxygen_ml_dl: float
perfusion: float
color: tuple
```


Instance attributes assigned directly in this class: none detected.

### Method `resistivity_ohm_m`

```python
def resistivity_ohm_m(self)
```

Decorators: `property`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return round(1.0 / self.conductivity_s_m, 3)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
round(1.0 / self.conductivity_s_m, 3)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`round`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["TissueProperty"]
  C --> M0["resistivity_ohm_m"]
```
