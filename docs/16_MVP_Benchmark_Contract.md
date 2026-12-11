# AstroAgents MVP Benchmark Contract

This contract defines the initial benchmark shape for the one-target Kepler
light-curve MVP. It makes the evaluation requirements concrete without
pretending that exact target IDs or a final benchmark size have been validated.
The dataset strategy is described in
[`Phase 0 - Project Specification/02_Dataset.md`](Phase%200%20-%20Project%20Specification/02_Dataset.md).

## Evaluation boundary

Each case is split into two access surfaces:

1. **Agent-visible input:** case ID, target/source identifiers needed to load
   the data, the light curve and quality information, allowed public metadata,
   and the research question.
2. **Evaluator-only truth:** injection parameters or catalog-derived labels,
   expected signal class, reference period/epoch/duration/depth where known,
   and provenance for the label.

The research workflow and its agents must never receive evaluator-only truth.
The evaluation runner loads that truth separately after the research run has
finished. A case is invalid if its labels or file paths can leak through the
agent-visible dataset, prompts, logs, or retrieval corpus.

## Initial benchmark categories

| Category | Positive cases | Negative / confounder cases | Primary measures |
|---|---|---|---|
| Periodic signal | Known or injected periodic signals | No injected periodic signal; non-periodic variability where available | Detection precision/recall/F1; relative period error for detections |
| Transit-like signal | Known or injected transit-like events | No transit injection; eclipsing-binary or instrumental/artifact confounders where labels support them | Transit precision/recall/F1; period/depth/duration errors when ground truth exists |
| Signal characterization | Cases with reliable reference period and signal parameters | Cases where the signal is absent or the parameter is not defined | Relative/absolute parameter errors and explicit abstention/uncertainty handling |

Use simulated/injected data for controlled numerical ground truth and real
Kepler targets/catalogs for realistic retrieval and confounder coverage. The
NASA Exoplanet Archive documents DR25 modified light-curve products INJ1
(on-target planet-like injection), INJ2 (off-target injection), and INJ3
(eclipsing-binary-like injection); the full collections are listed as 625 GB,
149 GB, and 41 GB respectively. INV and SCR are false-positive stress sets,
but the product table does not list their modified light curves. Do not download
the full archives for the MVP or treat INV/SCR results as usable light-curve
cases until the required time-series products are located and validated.

For an initial, small controlled benchmark, evaluate a deterministic local
injection harness that adds known periodic/transit-like signals to selected
real Kepler baselines and retains the exact injection recipe in evaluator-only
labels. Pair each injected case with its unmodified baseline. Label these as
software-injected controls, not NASA DR25 products; document the signal model
and realism limits. Preserve real-world catalog cases as a separate evaluation
category. Do not claim that catalog labels are perfect truth: preserve label
source, version, and known caveats with each case.

Sources: [NASA Exoplanet Archive simulated Kepler data](https://exoplanetarchive.ipac.caltech.edu/docs/KeplerSimulated.html),
[Kepler data product overview](https://exoplanetarchive.ipac.caltech.edu/docs/Kepler_Data_Products_Overview.html).

For the first controlled transit case, use a deterministic box-shaped flux
decrement with instantaneous ingress/egress, because that is the signal family
tested by the MVP BLS search. Define the depth as a fractional decrease from
the valid baseline flux, duration and period in days, and epoch in the input
time system. The injected signal is `flux * (1 - depth)` when phase is within
the transit window and unchanged otherwise. Preserve all invalid cadences and
quality values without injecting into them. Store the complete injection
parameters and recipe version only in evaluator-only truth. This deliberately
tests detection/characterization, not realistic transit morphology; a more
physical limb-darkened model is future benchmark coverage. Choose parameters
only after baseline period/alias analysis, so the synthetic period is not
confounded with a strong pre-existing signal.

## Retrieval validation fixture

On 2026-12-11, MAST Astroquery retrieval was validated for KIC 11904151
(Kepler-10), using the `kplr011904151` target name. One public DR25 long-cadence
file, `kplr011904151-2009131105131_llc.fits` (quarter product), was downloaded
to `data/raw/validation/` and parsed with Astropy. It contains 476 rows, 469
finite time/PDCSAP-flux pairs, 439 pairs with zero SAP quality flags, and 37
nonzero SAP quality rows. The flux unit is e-/s; the time is BJD - 2454833.
This is a retrieval/parser smoke fixture only. Kepler-10 has known confirmed
planet candidates, so it is not a negative or hidden-ground-truth case. Keep it
out of any train/validation/holdout split unless a case-specific protocol is
defined.

## Case record

Each case must have a stable ID and two physically/access-controlled records.
The exact serialization is an implementation choice; the logical fields are
required.

**Agent-visible record**

- `case_id`
- `target_id` and mission/source identifiers
- data product and version, cadence/quarter where applicable
- research question / task category
- accessible light-curve reference and public metadata

**Evaluator-only record**

- `case_id` (join key)
- truth provenance: source/catalog or injection recipe and version
- signal-present and signal-class labels, nullable if unknown
- expected period, epoch, duration, depth, and uncertainty/tolerance where
  available
- split (`development`, `validation`, or `holdout`)
- caveats and exclusion rationale

The join key is the only field that must be shared. Keep evaluator-only files
outside agent-readable paths and do not mount them into the backend or expose
them through APIs.

## Scoring rules

- **Detection:** compute precision, recall, and F1 over labeled cases. Report
  class counts and undefined metrics when a split lacks positive or negative
  examples; do not silently substitute zero.
- **Period estimation:** score only cases with a valid reference period. Record
  the adopted period-alias policy and tolerance before comparing predictions;
  include relative error and the fraction of cases within tolerance.
- **Transit characterization:** score depth/duration/epoch only where the
  source provides defensible references. Record units and tolerances per
  parameter; do not score missing labels as failures.
- **Workflow/evidence/safety:** evaluate tool permissions, numerical
  verification, report evidence references, unsupported claims, and iteration
  limits from structured events and deterministic checks where possible.
  LLM-judge results are supplementary and reported separately.
- **Reporting:** show category metrics and coverage separately. Do not combine
  them into a single opaque score.

## Initial case-selection gate

Before locking actual case IDs or size, the dataset preparation work must:

1. Demonstrate retrieval and parsing for at least one real Kepler light curve.
2. Demonstrate at least one controlled positive and one controlled negative
   case with truth provenance that can be withheld from agents.
3. Confirm units, time basis, cadence/quality handling, and the source of each
   expected parameter.
4. Check for leakage/duplicates across development, validation, and holdout
   splits.
5. Record availability, licensing/access constraints, storage footprint, and
   reproducibility of the case manifest.

Until this gate is met, case counts, target IDs, exact benchmark composition,
and numeric pass thresholds remain **open**. The initial benchmark should be
small enough for repeatable local evaluation; expand only after the pipeline
works end to end.

## MVP acceptance

Milestone 0 is complete when the agent/evaluator boundary is implemented in the
case layout, each case has traceable label provenance, category metrics and
scoring tolerances are defined, and at least the minimum positive/negative
controlled examples pass the selection gate. The numeric performance threshold
for declaring scientific success is a separate decision to make after baseline
results are measured; do not invent a pass score before the baseline exists.
