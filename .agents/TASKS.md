# Active Work

This file is the shared progress handoff for all agents and contributors.
Read it before starting work and update it whenever task status changes. At the
end of every work turn, record what changed, what remains, and the next action.

## Current project objective

Deliver the AstroAgents MVP defined in
[`docs/Phase 0 - Project Specification/14_MVP_Scope.md`](../docs/Phase%200%20-%20Project%20Specification/14_MVP_Scope.md): one Kepler light-curve target per investigation, deterministic signal analysis, evidence retrieval, competing hypotheses and critique, a provenance-aware report, and evaluation.

## Current status

- **Phase:** Milestone 0 — requirements and benchmark contract.
- **Completed this turn:** Installed Astropy/Astroquery in the ignored local `.venv` for validation only; verified MAST retrieval and FITS parsing for Kepler-10; added a documented 77,760-byte raw validation fixture; updated the benchmark contract with official DR25 injection groups/sizes and a deterministic box-transit recipe for small software-injected controls.
- **Portfolio assessment:** One light curve proves data access/parsing only; it is not a sufficient evaluation dataset or complete portfolio deliverable. No multi-terabyte archive is required. Focus next on a reproducible, evaluated end-to-end vertical slice with a small curated benchmark.
- **In progress:** Define deterministic injection recipe and choose eligible baseline targets without known labels leaking into the agent workflow.
- **Blocked by:** Nothing.
- **Next action:** Establish baseline-target eligibility using public KOI/TCE metadata, then implement the small reproducible retrieval/preparation path and local injection manifest with truth separated from agent-visible files.

## Work log

| Date | Work completed | Remaining / next action |
|---|---|---|
| 2026-12-11 | Created agent handoff files and implementation plan; updated `AGENTS.md`, README, and startup guide to establish the Kepler MVP as the current scope. | Inspect existing contracts/data/evaluation and finish Milestone 0 before building science tools. |
| 2026-12-11 | Inspected schemas/data/evaluation and documented the benchmark contract and agent/evaluator boundary. Confirmed core areas are empty stubs with no checked-in cases. | Validate source retrieval and controlled benchmark candidates; exact IDs and thresholds remain open. |
| 2026-12-11 | Retrieved and parsed one MAST Kepler-10 light curve; recorded its data URI, checksum, and parsing counts. Confirmed official DR25 injection archives exist but are too large for wholesale MVP download; documented local controlled injections as a candidate strategy. | Define a reproducible small injection recipe and eligibility/label isolation rules; then implement data preparation. |
| 2026-12-11 | Assessed portfolio sufficiency: the downloaded fixture is a retrieval smoke sample, not meaningful benchmark coverage. A small curated dataset plus working science, workflow, evaluation, and demo is the right target. | Establish target eligibility and implement the focused end-to-end MVP; do not expand archive volume for its own sake. |

## Update protocol

At the beginning of every task/turn, read this file and `.agents/MEMORY.md`.
At the end of every work turn, update the status and work log here, even when
the only outcome is a decision, investigation result, or blocker. Do not mark
work complete unless the defined deliverable is actually complete. Keep entries
concise and date them using the project/user timezone.
