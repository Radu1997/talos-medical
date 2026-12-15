# Frozen Q3 acquisition and net-growth protocol

Status: prospective protocol `q3_molecular_cellular_linkage_v2`; no Q3 acquisition or fitting has started. Read `protein-tissue-q2-acquisition-decision.md` and `protein-tissue-q2-profile-migration.md`. A Q2 measurement pass is useful but is not itself a Q3 linkage receipt.

## Question and endpoint

Estimate **context-specific net viable-cell growth rate `g` in `day^-1`** for declared endogenous MCF-10A ERBB2 V777L and separately analyzed targeted-WT controls under untreated `0.2 ng/mL EGF`. Parental MCF-10A remains a separate comparator. Do not pool WT clones, substitute MCF7/overexpression/double-knock-in material, or silently change EGF/treatment conditions.

The first estimand is net growth, not separate proliferation and death rates, tissue growth, or a protein-activity kinetic constant. A molecular association requires a qualified Q2 endpoint and appropriately repeated molecular/count linkage; a single 48-hour snapshot cannot identify a time-varying activity law.

## Acquisition design to freeze before unblinding contrasts

1. **Material:** record clone identity/evidence, targeted-WT identity, culture background, authentication, mycoplasma status, passage range, and all other edits. Unknown or contradictory target identity blocks the target comparison.
2. **Conditions:** untreated, `0.2 ng/mL EGF`, explicit medium and dosing schedule. Define time zero operationally as the first qualified baseline count immediately before the declared EGF exposure; retain actual timestamps and any pre-equilibration period.
3. **Prospective observation schedule:** nominal `0, 24, 48, 72 hours`, with actual timestamps and a source-compatible molecular harvest at 48 hours. This is a proposed acquisition schedule, not observed data or a universal sufficiency claim. If pilot evidence shows lag, density limits or time-varying growth, revise and version the protocol before target contrasts are reviewed.
4. **Counts:** calibrated baseline viable counts at every biological replicate and viable counts at each follow-up. Record counting instrument/method, calibration, dilution, viability rule, detection limits, saturation/confluence and raw instrument output. Background-corrected positive counts are needed for a log-slope analysis; arbitrary zero counts are not logged.
5. **Replication and randomization:** independently initiated cultures/batches with nested technical wells. Choose their number from a prospective precision/design analysis; three is a planning starting point, not automatic biological sufficiency. Randomize clone/condition positions across plates, record plate maps, and keep culture identity blinded during counting/QC where feasible.
6. **Molecular/count linkage:** when molecular harvest is destructive, use validated sister wells sharing clone, culture batch, plate, EGF/treatment, time origin and handling. Record exact well-to-well and lysate maps and molecular time. A cell-line name or nominal condition alone is not linkage.
7. **QC:** freeze inclusion/exclusion, acceptable count calibration, confluence/density range, instrument flags, molecular QC, missingness and outlier handling before viewing mutation-control effects. Preserve rejected observations and reasons.

## Analysis contract

For a justified constant-rate window:

```text
dN/dt = g N
log N(t) = log N(0) + g t
```

Estimate `g` on the declared viable-count scale with its observation model; a log-linear slope is a reference fixture and, where valid, an analysis route. Convert hours to days explicitly. Inspect baseline, lag, density and time-varying effects before adopting the exponential approximation. Do not select a time window because it favors a clone.

Retain raw counts, background corrections and limits of detection. Zero, saturated, or invalid counts remain unavailable/censored under a declared count model rather than receiving an arbitrary pseudocount. Technical wells do not increase independent biological sample size; uncertainty clusters at independent culture/batch level and retains shared plate/reagent dependence.

If separate rates are requested, specify an independent death/turnover assay and its sampling/clearance model. Viable counts alone identify only `g = proliferation - death`; multiple birth/death pairs produce the same net rate. A one-time dead-cell fraction is not automatically a death flux.

## State and acceptance evidence

- Current `q3_started=false`, `eligible_for_cell_rate_fit=false`; Q2 acquisition remains blocked.
- Analytic fixture: known `N(0)` and `g` must recover the expected slope and units; invalid counts must reject.
- Identifiability fixture: distinct proliferation/death pairs with equal net growth must remain indistinguishable from viable counts alone.
- Linkage fixture: wrong clone, context, culture, actual time or sister-well map must block.
- Real success requires independently acquired counts, qualified linkage, an immutable protocol/config hash and preserved rights. No simulated trajectory can fill these gates.

No experiment, author contact, model fitting, training, GPU or clinical interpretation is authorized by this protocol.
