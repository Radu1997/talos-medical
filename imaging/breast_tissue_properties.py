"""Biochemical / biophysical properties of breast tissue microenvironments.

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
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class TissueProperty:
    label: str
    conductivity_s_m: float
    permittivity: float
    stiffness_kpa: float
    diffusion_mm2_s: float
    oxygen_ml_dl: float
    perfusion: float
    color: tuple

    @property
    def resistivity_ohm_m(self):
        return round(1.0 / self.conductivity_s_m, 3)


# The breast tumour microenvironment and its surrounding tissue types.
TISSUE_PROPERTIES = {
    'adipose': TissueProperty('adipose (fat)', 0.06, 10.0, 4.0, 0.9e-3, 4.5, 0.20, (240, 226, 190)),
    'fibrous': TissueProperty('fibrous stroma', 0.40, 45.0, 25.0, 0.4e-3, 3.5, 0.40, (205, 200, 195)),
    'glandular': TissueProperty('glandular / lobular', 0.55, 50.0, 12.0, 0.6e-3, 3.0, 0.55, (205, 180, 190)),
    'tumour': TissueProperty('tumour (malignant)', 1.10, 65.0, 70.0, 0.25e-3, 1.2, 0.65, (230, 90, 60)),
    'necrotic': TissueProperty('necrotic / hypoxic', 0.30, 40.0, 12.0, 0.15e-3, 0.4, 0.05, (58, 42, 62)),
    'immune': TissueProperty('immune infiltrate', 0.55, 50.0, 6.0, 0.5e-3, 2.5, 0.70, (90, 160, 210)),
    'vessel': TissueProperty('blood vessel', 0.80, 65.0, 5.0, 1.2e-3, 9.0, 1.00, (200, 60, 60)),
}

TISSUE_ORDER = ['adipose', 'fibrous', 'glandular', 'tumour', 'necrotic', 'immune', 'vessel']


def tissue_by_label(label: str) -> TissueProperty:
    return TISSUE_PROPERTIES.get(label, TISSUE_PROPERTIES['fibrous'])


def property_table():
    """Return the properties as a list of dicts (for serialisation to the frontend)."""
    rows = []
    for key in TISSUE_ORDER:
        p = TISSUE_PROPERTIES[key]
        rows.append({'key': key, 'label': p.label,
                     'conductivity_s_m': p.conductivity_s_m,
                     'resistivity_ohm_m': p.resistivity_ohm_m,
                     'permittivity': p.permittivity,
                     'stiffness_kpa': p.stiffness_kpa,
                     'diffusion_mm2_s': p.diffusion_mm2_s,
                     'oxygen_ml_dl': p.oxygen_ml_dl,
                     'perfusion': p.perfusion,
                     'color': list(p.color)})
    return rows
