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
- The initial development pair and its scoring tolerances are defined in
  `docs/16_MVP_Benchmark_Contract.md`. Independent splits, real catalog cases,
  and a calibrated numeric MVP performance threshold remain open.

## Verified repository state (2026-12-11)

- `.agents/TASKS.md` and `.agents/MEMORY.md` were newly created because they
  were referenced by `AGENTS.md` but absent.
- The evaluation Python modules under `evaluation/` and model/schema modules
  under `backend/app/models/` and `backend/app/schemas/` are currently zero-byte
  stubs. Treat those areas as unimplemented until rechecked.
- The dataset specification describes Kepler DR25, KOI/TCE metadata, and
  injected/simulated evaluation data, but exact case IDs and label provenance
  have not yet been materialized in the repository.
- MAST Astroquery lookup works with `target_name='kplr011904151'` for KIC
  11904151; the unprefixed `KIC ...` string in `target_name` returned no rows.
  One 77,760-byte DR25 light-curve FITS product was retrieved and parsed. See
  `data/raw/validation/README.md`; it is explicitly a retrieval fixture, not a
  benchmark case.
- `backend/pyproject.toml` declares NumPy, Astropy, and Astroquery for Kepler
  data preparation and benchmark generation.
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
  Both scripts have been exercised on one Kepler-10 quarter and all 15 public
  long-cadence products (5,938,560 raw bytes; 45,514 retained rows across the
  full set). These outputs validate retrieval/preparation only, not benchmark
  eligibility or scientific detection. Metadata uses canonical `KIC-11904151`.
- The NASA Exoplanet Archive legacy API returned DR25 stellar, KOI and TCE
  responses while TAP returned HTTP 503. KIC 11904148 passed the catalog
  screen. Use quarter 9 for the v1 pair and preserve its recorded FITS digest.
- Build the pair offline with `scripts/build_kepler_benchmark.py`. Give the
  workflow access to one neutral `inputs/<case_id>/` directory per run, and
  keep the raw fixture, the second case, and evaluator truth outside the
  runtime. Both cases belong to the same development split. Group by target
  when adding splits. Use the pair for regression checks, and retain separate
  independent cases for future performance measurements.
- The Milestone 1 CLI consumes one prepared Kepler CSV by path and returns
  deterministic science JSON or a typed error. Store the preparation sidecar
  with the result. The benchmark runner compares output against evaluator
  truth only after the science process returns.
- The development screen uses BLS depth SNR >= 8 and at least three windows
  with at least two retained weighted cadences each. It preserved feature
  abstention on the baseline and recovered all four injected transit
  parameters within tolerance. The threshold needs independent validation.
- Milestone 2 persists investigation status, ordered progress events, and
  report/tool results in PostgreSQL. One session-locked worker per database
  recovers interrupted runs. The WebSocket replays events after a sequence
  cursor. Setup and route contracts are in docs/api/investigations.md.
- The backend uses server-configured prepared light-curve CSVs and sidecars
  named by canonical KIC ID. Evaluator truth stays outside the API. The
  report currently contains deterministic observations and provenance;
  agent-driven evidence and hypotheses build on the existing typed state.
- Milestone 3 invokes six scoped LangGraph roles through the PostgreSQL
  worker. Agent policies are deterministic. Progress attributes tool calls
  and result pointers to the investigation and graph iteration. Worker
  recovery reruns the graph from prepared inputs.
- Only the Data Scientist can read the prepared curve or execute numerical
  tools. The Critic can request one odd/even depth comparison on a supported
  BLS candidate. The Hypothesis Agent and Critic revisit the result, and a
  duplicate request is blocked. The Literature Agent uses a curated Kepler
  method reference pending broader Milestone 4 evidence retrieval.
- Milestone 4 retrieves reviewed methodological paraphrases from a versioned
  four-source Kepler catalog using signal-based topic selection. Optional
  ASTROAGENTS_NASA_ADS_TOKEN enables bounded metadata retrieval. ADS leads
  remain bibliography only. Tests stub the authenticated ADS response.
- Report citations carry verified, metadata-only, or rejected decisions.
  Rejected literature is excluded and reported as a limitation. Measured
  values and uncertainties point into the saved tool artifacts. Tool and
  report guardrails block inconsistent provenance, values or interpretations
  before publishing a result.
- Milestone 5 reopens investigations by run URL and replays persisted WebSocket
  events by sequence. Vite proxies HTTP and WebSockets on /api to FastAPI.
- New reports persist a digest-linked cadence snapshot. The browser plots the
  saved Lomb–Scargle spectrum and folds the saved cadences only on a supported
  BLS fit. Older result documents can omit the cadence snapshot.
- Milestone 6 uses evaluation/runner.py with a fresh public preparation
  sidecar from scripts/build_kepler_benchmark.py. Each read-only case runs
  offline in its own Docker container. Labels are joined after both exit.
- See docs/evaluation/controlled.md for replay, metrics and caveats. Two
  passes matched after excluding IDs, timing and dependent hashes. Baseline
  and injection produced 72 and 93 events. Methodological coverage was
  1/2 and 2/2 hypotheses respectively. This is one development target.
- The release demo runs via Docker Compose with one read-only prepared
  quarter for KIC-11904148, PostgreSQL 17 and a loopback Nginx proxy.
  The dataset job exits successfully before API startup. Only the web
  port is published. Use the native setup for additional targets.
- scripts/check_release.mjs checks the built page, HTTP submission, ordered
  WebSocket progress, cursor replay and saved baseline results. Recreating
  containers retained the browser report. Fresh Python 3.12 development
  dependencies passed all 28 tests and the pair reproduced and rescored.
- Backend CI runs ruff check app tests and mypy app from backend before
  pytest. Pass None explicitly for the start span duration before expanding
  JSON metadata. The disabled Deploy switch is read in a step and exposed
  as a job output for the downstream conditions.
- The workspace now accepts numeric KIC IDs or canonical IDs and retrieves
  a single public long-cadence quarter when no prepared data exists. Prefer
  the largest reported FITS to keep the analysis within the BLS grid limit.
  Configurable ASTROAGENTS_CONFIRM_BYTES defaults to 5000000 per user choice.
  Unknown or larger sizes require confirmation before queueing. The demo
  volume stays read-only and the downloads volume persists validated data.
- Live KIC-11904151 retrieval selected kplr011904151-2013011073258_llc.fits
  (506880 bytes), with 4034 retained cadences. Confirmed both cancel and
  approval on a separate Compose instance with a low threshold.
- GET /api/targets uses Mast.Caom.Filtered to request only public Kepler
  long-cadence target names. The live CSV had 207656 unique IDs and was
  2907495 bytes. The saved index is in the downloads volume. Refresh
  failures keep the previous list. Choosing a row only fills the form.
