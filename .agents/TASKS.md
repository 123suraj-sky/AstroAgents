# Active Work

This file is the shared progress handoff for all agents and contributors.
Read it before starting work and update it whenever task status changes. At the
end of every work turn, record what changed, what remains, and the next action.

## Current project objective

Deliver the AstroAgents MVP defined in
[`docs/Phase 0 - Project Specification/14_MVP_Scope.md`](../docs/Phase%200%20-%20Project%20Specification/14_MVP_Scope.md): one Kepler light-curve target per investigation, deterministic signal analysis, evidence retrieval, competing hypotheses and critique, a provenance-aware report, and evaluation.

## Current status

- **Phase:** Milestone 0 case selection / Milestone 1 data-access implementation.
- **Branch:** `feature/kepler-mvp-foundation`.
- **Recent commits:** `c085105` — planning/handoff docs and validation fixture; `6a14b91` — Kepler retrieval and preparation scripts; `27c4472` — project-focused branch naming policy.
- **Git completion rule:** Push the feature branch and merge/push `master` only after the documented milestone acceptance criteria are complete. Current milestone is still open.
- **Completed this turn:** Added the feature-branch commit rule to `AGENTS.md`; implemented one-KIC MAST long-cadence retrieval with a checksummed manifest and FITS cleaning/normalization to CSV with provenance metadata; declared NumPy, Astropy, and Astroquery dependencies; documented the data workflow.
- **Portfolio assessment:** One light curve proves data access/parsing only; it is not a sufficient evaluation dataset or complete portfolio deliverable. No multi-terabyte archive is required. Focus next on a reproducible, evaluated end-to-end vertical slice with a small curated benchmark.
- **In progress:** Identify eligible baseline targets and exercise the new retrieval/preparation path; keep benchmark truth outside agent-visible files.
- **Blocked by:** Nothing.
- **Next action:** Validate the scripts on the existing Kepler-10 fixture and use public KOI/TCE metadata to select one baseline candidate; then build the local injection manifest and evaluator-only truth format.

## Work log

| Date | Work completed | Remaining / next action |
|---|---|---|
| 2026-12-11 | Created agent handoff files and implementation plan; updated `AGENTS.md`, README, and startup guide to establish the Kepler MVP as the current scope. | Inspect existing contracts/data/evaluation and finish Milestone 0 before building science tools. |
| 2026-12-11 | Inspected schemas/data/evaluation and documented the benchmark contract and agent/evaluator boundary. Confirmed core areas are empty stubs with no checked-in cases. | Validate source retrieval and controlled benchmark candidates; exact IDs and thresholds remain open. |
| 2026-12-11 | Retrieved and parsed one MAST Kepler-10 light curve; recorded its data URI, checksum, and parsing counts. Confirmed official DR25 injection archives exist but are too large for wholesale MVP download; documented local controlled injections as a candidate strategy. | Define a reproducible small injection recipe and eligibility/label isolation rules; then implement data preparation. |
| 2026-12-11 | Assessed portfolio sufficiency: the downloaded fixture is a retrieval smoke sample, not meaningful benchmark coverage. A small curated dataset plus working science, workflow, evaluation, and demo is the right target. | Establish target eligibility and implement the focused end-to-end MVP; do not expand archive volume for its own sake. |
| 2026-12-11 | Created `codex/kepler-mvp-foundation` and committed the planning/handoff/validation batch as `c085105`. Added the ongoing feature-branch commit rule and implemented first MAST download and FITS preparation scripts with dependency declarations and data workflow docs. | Validate the scripts on the sample; select eligible baselines and implement evaluator-isolated injection cases. |
| 2026-12-11 | Renamed the working branch to `feature/kepler-mvp-foundation` and clarified in `AGENTS.md` and shared memory that branch names must describe project work and must not contain AI/tool brand names. | Continue with script validation and benchmark baseline selection. |
| 2026-12-11 | Added the requested milestone-completion flow: push the feature branch, merge into `master`, and push `master` after acceptance criteria are met, subject to remote protections. | Current milestone remains incomplete; continue data-path validation and benchmark selection before publishing/merging. |

## Update protocol

At the beginning of every task/turn, read this file and `.agents/MEMORY.md`.
At the end of every work turn, update the status and work log here, even when
the only outcome is a decision, investigation result, or blocker. Do not mark
work complete unless the defined deliverable is actually complete. Keep entries
concise and date them using the project/user timezone.
