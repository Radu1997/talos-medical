# Acquisition-specific MRI observation specification

Status: proposed contract for a future qualified acquisition; no DCE kinetic fit or patient-specific signal calibration has been performed. Existing spin-echo and transport fixtures remain numerical tools, not validation of the acquired I-SPY1 crop.

## Separate the layers

1. **Tissue state:** measured or scenario-labeled cell/tissue parameters with physical support and uncertainty.
2. **Sequence and signal formation:** exact series/frame, magnetization preparation, TR/TE/flip angle, timing, field/coil, contrast injection, relaxation and calibration.
3. **Sampling/reconstruction:** k-space or declared reconstructed-image substitute, motion, PSF/slice profile, interpolation, normalization and noise stage.
4. **Molecular/spatial support:** physical section-to-scan transform and partial-volume masks. This support operator is distinct from a signed or complex MRI point-spread function.

Original MRI bytes remain unchanged. Display normalization is not a physical calibration, and a fine display grid does not increase biological or image resolution.

## DCE inventory and identifiability

For each candidate DCE series, inventory complete pre/post time frames, actual acquisition times, injection start/dose/rate, TR/TE/flip angle, baseline T1 and B1 calibration where needed, relaxivity/signal-concentration conversion, arterial-input assumptions, motion and reconstruction. Verify the exact `ISPY1_1002` series rather than inheriting parameters from the collection-level protocol.

The existing `quantitative_dce_requirements` contract requires `aif`, `baseline_t1_s`, `relaxivity_per_mm_s`, `time_unit`, and `signal_conversion`; these are necessary inputs to its scoped quantitative check, not proof that every biological parameter is identifiable. Missing sequence metadata produces an explicit unavailable state.

A candidate spoiled-gradient-echo model for a qualified experiment is:

```text
S proportional to rho * sin(alpha) * (1-E1) / (1-cos(alpha)*E1) * exp(-TE/T2*)
E1 = exp(-TR/T1)
```

This is a sequence-specific idealized starting model; actual spoiling, RF, relaxation, reconstruction and contrast effects must be assessed. It must not be replaced with the existing spin-echo equation merely because both produce image intensity.

Tracer concentration coupling and kinetic modeling are separate steps. A normalized static crop cannot independently identify perfusion, permeability, extracellular volume, plasma volume and molecular cause. `Ktrans` is model-dependent, not universally pure permeability. If quantitative requirements are unavailable, use only a declared empirical signal/enhancement feature with its support and normalization; do not label it concentration or `Ktrans`.

## Observation and uncertainty contract

- Mix compartment **signals** under the declared sequence/PSF model, not RNA counts with an MRI kernel. Preserve complex mixing before magnitude where applicable.
- Use acquisition-appropriate noise at the reconstruction stage; PNG-like additive noise is not a default physical model.
- Propagate shared calibration, arterial-input and transform uncertainty jointly. Do not treat correlated voxels as independent subjects.
- Report voxel/slice support, effective resolution, motion, partial volume and unsupported regions. A one-section measurement cannot become whole-volume measured coverage.
- Compare predicted observables with independent measured series/frames under a frozen split. A same-generator forward/reverse check is numerical verification only.

## Current decision for `ISPY1_1002`

The reviewed local file is a measured MRI volume with a real expert mask and synthetic RNA overlay. It does not have an established matched tissue section or the complete quantitative-DCE evidence chain. Therefore:

- `quantitative_dce_kinetics`: **blocked — missing verified acquisition/calibration inputs**.
- `registered_molecular_mri_measurement`: **blocked — no matched measured section/registration**.
- `empirical_image_feature`: available only as a separately declared image-derived quantity; it is not a molecular endpoint.

No new scan synthesis, kinetic fitting, GPU, training, patient prediction or clinical claim is authorized by this specification.
