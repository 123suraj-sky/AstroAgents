# Active Work

This file is the shared progress handoff for all agents and contributors.
Read it before starting work and update it whenever task status changes. At the
end of every work turn, record what changed, what remains, and the next action.

## Current project objective

Deliver the AstroAgents MVP defined in
[`docs/Phase 0 - Project Specification/14_MVP_Scope.md`](../docs/Phase%200%20-%20Project%20Specification/14_MVP_Scope.md): one Kepler light-curve target per investigation, deterministic signal analysis, evidence retrieval, competing hypotheses and critique, a provenance-aware report, and evaluation.

## Current status

- **Phase:** Milestone 0 benchmark and requirements complete. Milestone 1 data access and science tools are next.
- **Branch:** `feature/kepler-mvp-foundation`.
- **Recent commits:** `c085105` — planning/handoff docs and validation fixture; `6a14b91` — Kepler retrieval and preparation scripts; `27c4472` — project-focused branch naming policy; `ca3f9ee` — milestone push/merge policy.
- **Git completion rule:** Push the feature branch and merge/push `master` after documented acceptance checks pass.
- **Completed this turn:** Used the NASA archive legacy API to screen KIC 11904148, pinned the public DR25 quarter 9 FITS, and built the paired development cases with separate case inputs and evaluator labels. Documented the request, report, and failure shapes and the characterization tolerances.
- **Portfolio assessment:** One light curve proves data access/parsing only; it is not a sufficient evaluation dataset or complete portfolio deliverable. No multi-terabyte archive is required. Focus next on a reproducible, evaluated end-to-end vertical slice with a small curated benchmark.
- **Blocked by:** Nothing for Milestone 0. NASA TAP returned HTTP 503. Working legacy queries supplied the needed catalog evidence.
- **Next action:** Implement typed deterministic periodogram, BLS, anomaly, and signal feature tools. Use the development pair as the first regression fixture and add independent evaluation targets before assessing generalization.

## Work log

| Date | Work completed | Remaining / next action |
|---|---|---|
| 2026-12-11 | Created agent handoff files and implementation plan; updated `AGENTS.md`, README, and startup guide to establish the Kepler MVP as the current scope. | Inspect existing contracts/data/evaluation and finish Milestone 0 before building science tools. |
| 2026-12-11 | Inspected schemas/data/evaluation and documented the benchmark contract and agent/evaluator boundary. Confirmed core areas are empty stubs with no checked-in cases. | Validate source retrieval and controlled benchmark candidates; exact IDs and thresholds remain open. |
| 2026-12-11 | Retrieved and parsed one MAST Kepler-10 light curve; recorded its data URI, checksum, and parsing counts. Confirmed official DR25 injection archives exist but are too large for wholesale MVP download; documented local controlled injections as a candidate strategy. | Define a reproducible small injection recipe and eligibility/label isolation rules; then implement data preparation. |
| 2026-12-11 | Assessed portfolio sufficiency: the downloaded fixture is a retrieval smoke sample, not meaningful benchmark coverage. A small curated dataset plus working science, workflow, evaluation, and demo is the right target. | Establish target eligibility and implement the focused end-to-end MVP; do not expand archive volume for its own sake. |
| 2026-12-11 | Created the project-named feature branch and committed the planning/handoff/validation batch as `c085105`. Added the ongoing feature-branch commit rule and implemented first MAST download and FITS preparation scripts with dependency declarations and data workflow docs. | Validate the scripts on the sample; select eligible baselines and implement evaluator-isolated injection cases. |
| 2026-12-11 | Renamed the working branch to `feature/kepler-mvp-foundation` and clarified in `AGENTS.md` and shared memory that branch names must describe project work and must not contain AI/tool brand names. | Continue with script validation and benchmark baseline selection. |
| 2026-12-11 | Added the requested milestone-completion flow: push the feature branch, merge into `master`, and push `master` after acceptance criteria are met, subject to remote protections. | Current milestone remains incomplete; continue data-path validation and benchmark selection before publishing/merging. |
| 2026-12-11 | Retrieved and prepared all 15 public Kepler-10 long-cadence products; output contains 45,514 retained cadences across products. Canonicalized KIC display IDs. The NASA Exoplanet Archive TAP metadata query returned HTTP 503, so baseline eligibility is still unverified. | Retry KOI/TCE metadata via an official interface, select an eligible baseline, analyze its existing periodic signals, then implement isolated controlled cases. |
| 2026-12-11 | Screened KIC 11904148 against official catalogs and built the quarter 9 development pair. The reference BLS recovered the injected period at 3.4102 days. Recorded data provenance, case isolation, tolerances, and the MVP report contract. | Build and validate the Milestone 1 science tools. |

## Update protocol

At the beginning of every task/turn, read this file and `.agents/MEMORY.md`.
At the end of every work turn, update the status and work log here, even when
the only outcome is a decision, investigation result, or blocker. Do not mark
work complete unless the defined deliverable is actually complete. Keep entries
concise and date them using the project/user timezone.
