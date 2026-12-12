# Controlled Kepler evaluation

Run from the repository root with Docker running and the backend development
dependencies installed. The first build needs network access for dependencies.
Use fresh output directories. Rebuild older bundles to include the public
preparation sidecar.

```powershell
python scripts/build_kepler_benchmark.py --output evaluation/generated/m6
python evaluation/runner.py evaluation/generated/m6 evaluation/generated/verified1
python evaluation/runner.py evaluation/generated/m6 evaluation/generated/verified2
python evaluation/runner.py evaluation/generated/m6 evaluation/generated/verified1 --rescore
python -m pytest evaluation/test_runner.py
```

Each run builds the backend image and records its ID in `image.txt`. The
runner passes only the public question and target on stdin. Each disposable
container has no network, a read-only root, scratch space in /tmp and one
read-only case mount. The backend build context excludes the evaluator and
fixture tree. The evaluator opens labels after both containers exit and
checks case identity and CSV digests. Only use trusted, freshly generated
inputs. Keep all output on the evaluator side.

## Reconstruct a result

Start with `summary.json`. Each case links the investigation UUID, curve,
label, trace and result hashes to separate metric groups. Open its
`trace.jsonl` in sequence order. The same backend logger emits structured
JSON to stderr for service investigations. Retain service logs alongside
the persisted reports and progress records for full replay. Local evaluation
also saves raw stderr. No hosted trace collector is required.

Follow a completed tool's result_reference from the root of `result.json`.
The dataset identifies the source and the tool method records effective
arguments, units and input digest. Observation pointers resolve to measured
values. Use retrieval candidate IDs and citation decisions to look up the
report's reviewed passages. The transit screen explains the hypothesis
branch. The first critic decision records the reason for a follow-up and
the budget check precedes its tool call. The assessment span covers final
numerical, evidence and interpretation checks. Errors record exception
classes only. A failed worker stops scoring and leaves stderr for diagnosis.

Rescoring repeats the checks and compares the whole summary, including hashes.
To compare independent runs, ignore UUIDs, timestamps, durations and hashes
of files containing those fields. Compare the remaining event sequence,
report, tool data and metrics. Dependency versions can drift on image rebuilds.

## Development pair measured on 2026-12-12

Both independent runs reproduced the same normalized reports, tool results,
traces and metrics. Each saved summary reproduced from its artifacts.

| Measure | KDR25-001 | KDR25-002 |
|---|---:|---:|
| Transit decision | Abstain | Candidate |
| Trace events | 72 | 93 |
| Permitted / total tool calls | 7 / 7 | 8 / 8 |
| Unnecessary calls | 0 | 0 |
| Critic follow-ups | 0 | 1 |
| Verified numerical observations | 2 | 9 |
| Verified / checked citations | 1 / 1 | 3 / 3 |
| Hypotheses with methodological support | 1 / 2 | 2 / 2 |
| Graph seconds, first pass | 5.83 | 6.91 |
| Graph seconds, second pass | 10.14 | 7.17 |

**Scientific results.** One true positive and one true negative, no false
positives or misses. Precision, recall and F1 were 1.0 on this pair. The
fundamental was recovered in 1 of 1 eligible cases at 3.410201875 days.
Relative period error was 0.00592%, wrapped epoch error 0.0031223 days,
duration error zero and fractional depth error 0.000002288. All passed
the [v1 tolerances](../16_MVP_Benchmark_Contract.md). Half, third, double
and triple periods are tracked separately as harmonics. Missing classes
yield null detection metrics. Abstentions have no fitted-parameter score.

**Agent behavior.** Event 39 recorded the screen in both cases. The baseline
critic left peak ambiguity unresolved at event 66. The injection triggered
an odd/even comparison at event 68 and a checked disposition at event 87.
Both trajectories matched the expected roles, permissions, tool order,
result links and one-follow-up budget. Selection accuracy counts distinct
expected tools divided by calls. Extra or repeated calls count as unnecessary.
Task success requires a valid path, correct classification and all applicable
tolerances. Report validation is a prerequisite to scoring.

**Evidence and system limits.** Coverage measures hypotheses linked to
reviewed methodological passages. The baseline lacks a passage for stellar
variability. Link validation cannot establish scientific truth or judge
reasoning quality. Both runs had zero guardrail blocks, failed spans, model
calls, tokens and model charges. Runtime excludes Docker startup and image
build. These offline deterministic runs use curated evidence only. No live
ADS, model judge or remote tracing service was tested.

Both cases share one development target and a provisional threshold. The
negative means no injection. There are no independent holdouts, realistic
eclipse confounders, independent variability or anomaly labels, or basis for
estimating performance across Kepler targets.
