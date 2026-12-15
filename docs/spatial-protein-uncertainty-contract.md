# Spatial/protein uncertainty contract

Status: proposed shared contract; unknown uncertainty remains unavailable, not zero. This document defines semantics, not calibrated biological intervals.

## Required uncertainty record

```text
quantity, endpoint, units, estimate
interval_target, interval_kind, interval_level, lower, upper
sampling_unit, independent_counts, technical_counts
assumptions, source_groups, dependency_hashes, propagation_method
calibration_domain, support_mask, effective_resolution, coverage_fraction
origin, status, unavailable_reason, clinical_release=false
```

`interval_target` distinguishes a latent biological/physical state, a population/context mean, and a specified future assay observation. `interval_kind` distinguishes an authored scenario range, technical repeatability interval, biological confidence/credible interval, and predictive interval. Labels cannot be upgraded by changing a filename, adding resamples, or displaying 95%.

Unknown values use `estimate=null`, `status=unavailable`, and a reason. Zero is a measurement only when the assay and QC support zero; no coverage, below-LOQ, outside support and rejected QC are different states.

## Correlation and propagation

- **Q2:** preserve pY1248/total-HER2 pairing, numerator/denominator covariance, shared controls, and independent culture/batch units. Technical views do not increase biological `n`.
- **Q3:** preserve baseline count, plate, sister-well, repeated-culture and shared reagent dependence. Net-growth uncertainty does not identify separate birth/death uncertainty.
- **Spatial:** project allele numerators and denominators through the same physical support operator before division. Retain shared molecules, capture offsets and joint transform draws; no independent perturbation of each spot/voxel.
- **Tissue/MRI:** retain shared parameters, model discrepancy, calibration/AIF and registration dependencies, compositional cell fractions and spatial residuals. Independent marginal voxel draws are not a plausible joint tissue realization.
- **Teacher comparison:** paired arm evaluation shares donor/batch/support and preprocessing draws. Feature, confidence and model errors are not independent merely because they come from separate files.

Use analytic propagation, joint Monte Carlo or hierarchical resampling only when its sampling model is declared and justified. Thousands of draws do not create independent patients, donors, cultures or specimens.

## Reporting and validation

Every interval report includes its target, kind, level, units, independent counts, assumptions and calibration domain. Evaluate empirical coverage with interval width, endpoint error, supported coverage and abstention. A universal 95% display is not calibrated 95% coverage.

All-abstention, unsupported resolution, zero reported uncertainty and unbounded intervals cannot pass a utility/calibration gate. Too few independent units produce descriptive uncertainty or `inconclusive`, not bootstrap-created confidence. Scenario ranges remain visibly authored assumptions in every map/export.

Maps must include native/requested/effective resolution, physical support, partial volume and unavailable masks. A measured section supports only its registered extent with uncertainty; unsupported 3D regions remain unavailable. UI overlays never change the source MRI or hide synthetic/missing origins.
