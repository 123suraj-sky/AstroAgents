"""Audit the actual execution against the two legal v1 trajectories."""

from app.guardrails.loop_control import MAX_REANALYSES
from app.guardrails.permissions import TOOL_SCOPES
from app.observability.tracing import TraceEvent
from app.workflow.state import InvestigationResult

BASE = [
    "load_light_curve",
    "calculate_periodogram",
    "run_box_least_squares",
    "detect_anomalies",
    "extract_signal_features",
    "search_literature",
    "verify_citations",
]


def audit(events: list[TraceEvent], result: InvestigationResult):
    report = result.report
    if not events or any(
        e.investigation_id != report.investigation_id or e.sequence != i
        for i, e in enumerate(events, 1)
    ):
        raise ValueError("Missing or cross-run trace events")
    if (events[0].kind, events[0].outcome, events[-1].kind, events[-1].outcome) != (
        "run",
        "started",
        "run",
        "completed",
    ):
        raise ValueError("Incomplete investigation")
    stack = []
    for event in events:
        key = (event.kind, event.operation, event.iteration)
        if event.outcome == "started":
            stack.append(key)
        elif event.duration_seconds is not None:
            if (
                not stack
                or stack.pop() != key
                or event.duration_seconds < 0
                or event.outcome != "completed"
            ):
                raise ValueError("Invalid span")
    if stack:
        raise ValueError("Unclosed spans")
    done = [e for e in events if e.outcome == "completed"]
    calls = [e for e in done if e.kind == "tool"]
    names = [e.operation for e in calls]
    follow = result.tools.transit_search.candidate_supported
    expected = BASE + (["compare_odd_even_depth"] if follow else [])
    agents = [e.operation for e in done if e.kind == "agent"]
    review = ["hypothesis_agent", "critic"]
    order = [
        "research_manager",
        "data_scientist",
        "signal_analyst",
        "literature_agent",
        *review,
    ]
    if follow:
        order.extend(["data_scientist", *review])
    allowed = sum(e.operation in TOOL_SCOPES.get(e.details["agent"], ()) for e in calls)
    selected = len(set(names) & set(expected))
    screens = [e.details for e in done if e.operation == "transit_screen"]
    sources = [e.details for e in done if e.kind == "retrieval"]
    citations = [
        (e.details["reference_id"], e.details["status"])
        for e in events
        if e.operation == "citation"
    ]
    permissions = [
        (e.details["agent"], e.details["tool"])
        for e in done
        if e.operation == "permission"
    ]
    transitions = [
        (e.details["tool"], e.details["result_reference"])
        for e in done
        if e.kind == "state" and e.details["result_reference"]
    ]
    checks = [e.operation for e in done if e.kind == "guardrail"]
    decisions = [
        e.details["disposition"]
        for e in done
        if e.kind == "decision" and e.operation == "critic"
    ]
    valid = (
        names == expected
        and agents == order + ["report"]
        and allowed == len(calls)
        and permissions == [(e.details["agent"], e.operation) for e in calls]
        and transitions == [(e.operation, e.details["result_reference"]) for e in calls]
        and max(e.iteration for e in events) <= MAX_REANALYSES
        and checks.count("tool_results") == 1 + int(follow)
        and "assessment" in checks
        and len(screens) == 1
        and screens[0]["supported"] == follow
        and screens[0]["source_sha256"] == report.dataset.curve_sha256
        and len(sources) == 1
        and sources[0]["candidate_supported"] == follow
        and {item.evidence_id for item in report.literature_evidence}
        <= set(sources[0]["candidates"])
        and citations
        == [(item.reference_id, item.status) for item in report.citation_checks]
        and decisions
        == (
            ["requested", report.critic_findings[-1].disposition]
            if follow
            else ["unresolved"]
        )
        and ("iteration_budget" in checks) == follow
        and (result.tools.odd_even_depth is not None) == follow
    )
    return dict(
        trajectory_valid=valid,
        permitted_calls=allowed,
        tool_selection_accuracy=selected / len(calls) if calls else None,
        unnecessary_calls=len(names) - selected,
        hypotheses=len(report.candidate_hypotheses),
        critic_decisions=decisions,
        reanalyses=names.count("compare_odd_even_depth"),
    )
