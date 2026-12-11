# Shared Project Memory

Persistent handoff notes for agents working on AstroAgents. Read this file and
`.agents/TASKS.md` at the start of every work turn. Add durable decisions,
constraints, and verified findings at the end of every work turn; do not use
this file as a duplicate task log.

## Source of truth

- The MVP definition is [`docs/Phase 0 - Project Specification/14_MVP_Scope.md`](../docs/Phase%200%20-%20Project%20Specification/14_MVP_Scope.md).
- Current implementation progress and next actions are in `.agents/TASKS.md`.
- If a high-level overview or older planning document conflicts with the MVP
  scope, prefer the MVP scope and record/reconcile the discrepancy.

## Confirmed project decisions

- **Scientific focus:** Kepler light curves; investigate periodic or
  transit-like signals, not unrestricted astronomical anomaly discovery.
- **MVP unit:** one target per investigation.
- **Core loop:** question → plan → deterministic analysis → signal
  interpretation → literature evidence → competing hypotheses → critique and
  conditional re-analysis → report → evaluation.
- **Scientific integrity:** separate measured observations, interpretations,
  and hypotheses; verify numerical claims with deterministic tools; preserve
  evidence and provenance in reports.
- **Evaluation:** use controlled/known cases with hidden ground truth where
  possible; agents must not receive evaluator-only labels.
- **Agent set:** Research Manager, Data Scientist, Signal Analyst, Literature,
  Hypothesis, and Critic are in the normal MVP workflow. Evaluation is an
  evaluation pipeline concern, not a routine research agent step.

## Open decisions and documentation gaps

- Exact benchmark composition/size is intentionally not fixed yet; decide it
  while building and validating dataset preparation.
- Select actual case IDs, source versions, label tolerances, and numeric MVP
  performance thresholds after confirming retrieval/parsing and measuring a
  deterministic baseline. See `docs/16_MVP_Benchmark_Contract.md`.

## Verified repository state (2026-12-11)

- `.agents/TASKS.md` and `.agents/MEMORY.md` were newly created because they
  were referenced by `AGENTS.md` but absent.
- The evaluation Python modules under `evaluation/` and model/schema modules
  under `backend/app/models/` and `backend/app/schemas/` are currently zero-byte
  stubs. Treat those areas as unimplemented until rechecked.
- `scripts/prepare_dataset.py`, `scripts/download_data.py`, and
  `data/README.md` are also zero-byte stubs; no prepared benchmark cases were
  found under `data/` during inspection.
- The dataset specification describes Kepler DR25, KOI/TCE metadata, and
  injected/simulated evaluation data, but exact case IDs and label provenance
  have not yet been materialized in the repository.
- MAST Astroquery lookup works with `target_name='kplr011904151'` for KIC
  11904151; the unprefixed `KIC ...` string in `target_name` returned no rows.
  One 77,760-byte DR25 light-curve FITS product was retrieved and parsed. See
  `data/raw/validation/README.md`; it is explicitly a retrieval fixture, not a
  benchmark case.
- `backend/pyproject.toml` does not declare Astropy or Astroquery. They were
  installed only into the ignored local `.venv` for this validation; no project
  dependency declaration has been changed.
- NASA Exoplanet Archive documents DR25 INJ1/INJ2/INJ3 modified light curves,
  but their listed bulk sizes are 625/149/41 GB. The listed modified light
  curve products are not available for INV/SCR. A small local deterministic
  injection harness over selected real baselines is a practical MVP benchmark
  candidate; label it clearly as software-injected and keep truth evaluator-only.
- The initial local controlled transit recipe is a box-shaped fractional flux
  decrement with instantaneous ingress/egress, exact period/duration/epoch/depth
  in evaluator-only truth, and no injection into invalid/quality-flagged
  cadences. Treat this as a detection/characterization control with explicit
  morphology limitations, not a physically complete transit model.
- Portfolio guidance: the 77,760-byte Kepler-10 sample is enough to validate
  retrieval and FITS parsing, but not enough to demonstrate generalization or
  agentic evaluation. A curated, reproducible benchmark and a working end-to-end
  vertical slice matter more than downloading large archives. Keep project scope
  narrow and explain benchmark/data limitations in the demo and documentation.

## Durable implementation guidance

- Follow `AGENTS.md` and the relevant specification docs before editing code.
- Do not confuse future platform ideas with MVP acceptance requirements.
- Keep unresolved choices explicitly marked as open; do not turn suggestions
  into confirmed decisions without evidence or user direction.
- Git handoff: work on a project-task/milestone-named feature branch (for
  example, `feature/kepler-mvp-foundation`), never a branch named for an AI
  agent, assistant, or tool brand. Stage specific files and commit when a
  milestone is complete or a cohesive significant change is ready. After a
  milestone's acceptance criteria are met, push the feature branch to `origin`,
  merge into `master`, then push `master`; follow required remote protections
  and never force-push. Never commit directly to `main`/`master` or publish an
  incomplete milestone.
- Data access implementation: `scripts/download_data.py` retrieves public MAST
  Kepler long-cadence `_llc.fits` products for one KIC and writes a SHA-256
  manifest; `scripts/prepare_dataset.py` filters finite TIME/PDCSAP flux with
  SAP_QUALITY == 0, normalizes per input product, and writes CSV plus metadata.
  These scripts have been authored but not yet exercised; keep this distinction
  clear until they are validated.
