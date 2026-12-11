# AstroAgents MVP Implementation Plan

This document turns the MVP requirements into an ordered build plan. The
authoritative feature scope remains
[`Phase 0 - Project Specification/14_MVP_Scope.md`](Phase%200%20-%20Project%20Specification/14_MVP_Scope.md).
Do not expand a milestone with V2/V3 ideas unless the MVP scope is explicitly
revised.

## MVP outcome

A researcher submits a question and one Kepler target. AstroAgents retrieves a
light curve, runs reproducible numerical analysis, gathers relevant scientific
evidence, forms and critiques candidate explanations, conditionally requests
additional analysis, and returns a report that preserves evidence, uncertainty,
and the distinction between observations, interpretations, and hypotheses.

## Milestones and acceptance checks

### 0. Requirements and benchmark contract

- Confirm one target per research run and the supported question/task boundary.
- Define request, output/report schema, error states, and provenance fields.
- Follow the agent/evaluator boundary and initial case categories in
  [`16_MVP_Benchmark_Contract.md`](16_MVP_Benchmark_Contract.md).
- Select a small initial set of real and controlled evaluation cases; keep
  evaluator-only labels unavailable to the workflow.
- Record open dataset/benchmark decisions in `.agents/MEMORY.md` rather than
  treating estimates as locked decisions.

**Complete when:** requirements have one agreed source, each report section has
a schema, the case layout enforces the agent/evaluator boundary, and the minimum
controlled positive/negative cases have known provenance and expected outputs.

The baseline API and report contract below defines the shape for later typed
models. The [MVP scope](Phase%200%20-%20Project%20Specification/14_MVP_Scope.md)
defines the content and the shared-state specification defines the underlying
evidence, hypothesis, and critique records.

| Record or report section | Required fields |
|---|---|
| Investigation request | `target_id` (one KIC identifier), `research_question` (nonempty string) |
| Report envelope | `investigation_id`, `schema_version`, `research_question`, `target_id` |
| Dataset | Mission, release, data product references and digests, coverage, time basis, flux units, quality policy |
| Methodology | Ordered method records with name, version, input references, parameters, and output references |
| Observed signals | Measured quantities with value, unit, optional uncertainty, and method or artifact reference |
| Signal characterization | Interpretations with observation references, confidence or abstention, and plausible confounders |
| Literature evidence | Evidence records with claim links, source identifier, and citation reference |
| Candidate hypotheses | Hypothesis ID, explanation, evidence for and against, and status |
| Critic findings | Finding ID, linked hypothesis, issue, severity, and disposition |
| Additional analysis | Requested method, reason, status, and optional result reference |
| Conclusions | Findings linked to observations or evidence, with their confidence or abstention |
| Uncertainties and limitations | Uncertainty or limitation, affected quantity or claim, and rationale |
| References | Stable reference ID with title, authors/date when available, and DOI, URI, or product identifier |
| Failure | Investigation ID when assigned, stage, error code, actionable message, and retryability |

Keep empty collections for report sections without applicable entries.
Classify observations, interpretations, and hypotheses in their respective
sections. Initial failure codes are `invalid_request`, `target_not_found`,
`data_unavailable`, `insufficient_data`, and `analysis_failed`. A valid
investigation that finds no supported signal can still produce a report.

### 1. Data access and deterministic science tools

- Retrieve a selected Kepler light curve and its metadata.
- Clean invalid/missing/flagged observations and retain processing provenance.
- Implement and validate periodogram, transit-like BLS search, anomaly checks,
  and signal-feature extraction as deterministic tools.
- Return typed results with units, method/version, warnings, and uncertainty
  where available.

**Complete when:** a selected target can be processed repeatably and produces
validated data products or a clear, typed failure; no LLM is responsible for
calculating scientific measurements.

### 2. Backend contracts and persistence

- Define typed API, workflow-state, tool, event, evidence, and report schemas.
- Persist investigation status and outputs sufficiently to retrieve a completed
  report and inspect its provenance.
- Expose start/status/result endpoints and live progress events needed by the
  MVP UI.

**Complete when:** a client can start a run, follow its progress, recover its
final structured report, and receive actionable errors for invalid requests or
unavailable data.

### 3. Agent workflow

- Implement the MVP agents and their defined inputs, outputs, state access, and
  least-privilege tool permissions.
- Route the workflow through analysis, signal interpretation, literature,
  hypotheses, and critique.
- Add bounded conditional re-analysis and explicit termination conditions.
- Keep numerical work in deterministic tools and scientific claims subject to
  the relevant guardrails.

**Complete when:** a run follows the intended path, the critic can trigger a
bounded additional analysis, and every transition and tool result is associated
with the run.

### 4. Evidence, guardrails, and report

- Retrieve relevant literature evidence and preserve citation metadata.
- Validate citations and claim/evidence links to the level supported by the
  configured sources.
- Enforce tool permissions, parameter/result checks, numerical verification,
  iteration limits, and observation/interpretation/hypothesis separation.
- Generate the structured report defined by the MVP scope.

**Complete when:** the report includes methods, computed observations,
interpretations, candidate hypotheses, critic findings, limitations, evidence,
and references; invalid or unsupported outputs are flagged rather than silently
presented as facts.

### 5. Research workspace UI

- Implement the MVP research start, live investigation, details/report, and
  required scientific visualization views from the MVP UI specification.
- Render progress, errors, evidence, uncertainty, and provenance from backend
  contracts rather than duplicating workflow logic in the frontend.

**Complete when:** a researcher can submit one target/question, follow progress,
inspect the three essential plots, and review the completed report and evidence.

### 6. Evaluation and observability

- Run the controlled benchmark against hidden labels and report scientific,
  agentic, evidence, and system metrics separately.
- Trace agent/model/tool/retrieval/guardrail/state events with run identifiers.
- Document known limitations and benchmark coverage.

**Complete when:** benchmark runs are repeatable, metrics can be traced to
individual cases and events, and the system can reconstruct why it produced a
given report. Do not collapse distinct metrics into an unexplained single score.

### 7. Release readiness

- Document local setup, configuration, dataset retrieval, and the end-to-end MVP
  workflow.
- Verify the implemented acceptance checks and ensure the README describes the
  delivered scope accurately.

**Complete when:** a new contributor can configure and run the MVP from the
documented instructions and reproduce at least one evaluation case.

## Turn-by-turn project memory protocol

At the start of every work turn, read `.agents/TASKS.md` and
`.agents/MEMORY.md`, then inspect the relevant specification and code. At the
end of every work turn, update task status/work log and add only durable
decisions, verified facts, or unresolved questions to memory. A turn that makes
no code change still records its decision, finding, or blocker. Keep the two
files concise: TASKS tracks current progress; MEMORY preserves context across
agents and sessions.

## Current sequencing note

Begin with Milestone 0, then Milestone 1. Do not start broad UI or multi-target
discovery work before the one-target science path and its data contract are
established. Exact benchmark size and composition remain open until dataset
preparation demonstrates what is practical.
