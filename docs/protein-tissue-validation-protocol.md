# Tissue dynamics validation protocol

Status: prospective design; existing M0/M1 remain authored scenarios, not calibrated tissue predictions. Read `protein-tissue-q3-protocol.md` and `spatial-mri-observation-spec.md`.

## Independent question

Does a declared tissue model reproduce **independently measured tissue observables** at supported locations and times, outside the cell-culture calibration domain? Do not validate against unmeasured latent states or against synthetic outputs from the same generator.

## Required measured validation release

| Observable | Required evidence |
|---|---|
| Cell density and composition | Independent cell-density/count method, compartment identities, spatial coordinates, physical support and uncertainty |
| Viability and necrosis | Qualified viability/death/necrosis measurement with timing and observation model; no inference from RNA alone |
| Extracellular and vascular context | Measured extracellular material and relevant perfusion/vascular context where the model uses them |
| Spatial and temporal support | Specimen/section/block identity, registration chain, acquisition time, treatment interval, native/effective resolution and uncovered masks |
| Molecular context | If used as an input, separately qualified abundance/activity measurements; structure predictions are not abundance or activity measurements |

Preserve raw observations, provenance, rights, independent donor/specimen units and model-blind evaluation partitions. Cell-culture parameters require an explicit tissue-domain transfer test; similarity of a cell-line name or a gene does not establish transfer.

## Model and discrepancy contract

1. Declare the state variables and directly comparable observables before fitting. Separate measurement error, parameter uncertainty and structural model discrepancy.
2. For transport, specify concentration units, diffusion tensor, source/supply, uptake/consumption, clearance, domain, initial condition and boundary conditions. No-flux is valid for the existing numerical fixture but is not automatically a living-tissue boundary.
3. Compare prespecified boundary/source families and report sensitivity; do not select whichever best matches held-out outcomes.
4. Require conservation including sources/sinks, nonnegative states, bounded compartment fractions, declared compartment totals, stable time stepping, and grid/time refinement against frozen numerical tolerances.
5. Preserve correlated parameter/registration/cell-mixture uncertainty. Independent voxel draws do not constitute a joint tissue realization.
6. Current `model/protein_tissue_bridge.py` describes fixed-domain viable/necrotic/remaining fractions. Its simplex invariants do not establish tumor shape growth, mechanics, cell counts or patient-specific trajectories.

## Evaluation and stopping rules

- Freeze training/calibration observables and independent validation observables before model fitting. Do not tune discrepancy, boundary or compartment choices on test outcomes.
- Compare predicted **observables**, including acquisition/support operators and their uncertainty, rather than latent state alone.
- Report error, interval target/coverage, supported area, abstention and independent sample counts. Broad intervals or an out-of-domain result can be correct; universal interval coverage or abstention is not utility.
- A single specimen can establish a narrow feasibility result, not population generalization. Separate specimen, donor and acquisition holdouts as the claim requires.
- If measurements cannot identify a parameter, report nonidentifiability or a broad range rather than manufacturing a precise estimate.

Acceptance requires source/sink balance and refinement fixtures, preservation of compartment bounds, explicit boundary sensitivity, and real independent observables. No tissue fit, new scan synthesis, patient claim or clinical release is currently authorized or justified.
