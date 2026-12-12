# Active Work

This file is the shared progress handoff for all agents and contributors.
Read it before starting work and update it whenever task status changes. At the
end of every work turn, record what changed, what remains, and the next action.

## Current project objective

Deliver the AstroAgents MVP defined in
[`docs/Phase 0 - Project Specification/14_MVP_Scope.md`](../docs/Phase%200%20-%20Project%20Specification/14_MVP_Scope.md): one Kepler light-curve target per investigation, deterministic signal analysis, evidence retrieval, competing hypotheses and critique, a provenance-aware report, and evaluation.

## Current status

- **Phase:** Kepler archive browser verified.
- **Branch:** feature/kepler-target-browser.
- **Completed this turn:** Cached 207,656 public long-cadence target IDs from MAST. Verified search, pagination, local availability and selection, 44 tests, lint, mypy and frontend build.
- **Next action:** Verify hosted workflows after publication.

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
| 2026-12-11 | Verified Milestone 0 on master and completed Milestone 1 science tools. Recovered the injected transit at 3.41020 days, abstained on the baseline, and verified repeatable CLI output. | Publish and merge Milestone 1, then implement backend contracts and persistence. |
| 2026-12-12 | Implemented and verified Milestone 2 with PostgreSQL, typed HTTP and WebSocket interfaces, one-target deterministic reports, and interruption recovery. | Publish and merge Milestone 2, then implement the agent workflow. |
| 2026-12-12 | Completed the Milestone 3 LangGraph agent workflow. Tested the direct report path, critic-driven re-analysis, and budget enforcement across the persisted API. | Publish and merge Milestone 3, then implement the evidence and guardrail milestone. |
| 2026-12-12 | Completed Milestone 4 with curated literature, typed citation decisions, source-linked observations, and fail-closed scientific verification. Verified the benchmark pair and rejection paths. | Publish and merge Milestone 4, then build the research workspace UI. |

| 2026-12-12 | Verified the research workspace with the injected and baseline cases, forced WebSocket reconnect, report reload, mobile width, and a missing target. | Publish and merge Milestone 5, then begin evaluation and observability. |

| 2026-12-12 | Built isolated evaluation and structured workflow tracing. Verified matching normalized reports and traces, transit tolerances, evidence coverage and 28 tests. | Publish Milestone 6 and continue release readiness. |

| 2026-12-12 | Verified release setup with a new database and Python environment, browser and HTTP/WebSocket checks, restart recovery and both benchmark cases. | See README and docs/release.md for reproduction. |

| 2026-12-12 | Fixed mypy failure at tracing.py:67, added static checks to release instructions and moved the deployment switch into a step. | Check hosted workflows after merge. |

| 2026-12-12 | Verified the previous CI fix on GitHub and delivered automatic single-quarter retrieval with a 5 MB threshold. Tested live MAST and the Compose workspace. | Keep independent benchmark runs offline. |

| 2026-12-12 | Added the on-demand MAST catalog browser. Verified live metadata and selection without FITS download. | Use Refresh list to update the saved index. |

## Update protocol

At the beginning of every task/turn, read this file and `.agents/MEMORY.md`.
At the end of every work turn, update the status and work log here, even when
the only outcome is a decision, investigation result, or blocker. Do not mark
work complete unless the defined deliverable is actually complete. Keep entries
concise and date them using the project/user timezone.
