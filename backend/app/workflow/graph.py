"""LangGraph workflow assembled from explicitly scoped agent operations."""

from pathlib import Path
from typing import Callable, Literal, TypeVar

from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from app.agents import (
    critic,
    data_scientist,
    hypothesis_agent,
    literature_agent,
    manager,
    signal_analyst,
)
from app.guardrails.evidence import verify_citations
from app.guardrails.loop_control import allow_reanalysis
from app.guardrails.permissions import require_tool_permission
from app.guardrails.scientific_claims import validate_assessment
from app.guardrails.tool_validation import validate_tool_results
from app.observability.tracing import record, workflow_span
from app.rag.evidence import VerifiedLiterature
from app.schemas.events import AgentRole, ToolName, WorkflowTrace
from app.schemas.reports import (
    AdditionalAnalysis,
    Conclusion,
    Dataset,
    Hypothesis,
    Interpretation,
    Limitation,
)
from app.schemas.research import InvestigationStatus, Stage
from app.schemas.tools import ToolResults
from app.services.report_service import build_report
from app.tools.data.light_curve import LightCurve
from app.workflow.state import InvestigationResult

T = TypeVar("T")
Progress = Callable[[Stage, str, WorkflowTrace], None]


class WorkflowOutput(TypedDict):
    result: InvestigationResult


class WorkflowState(TypedDict, total=False):
    plan: manager.ResearchPlan
    curve: LightCurve
    dataset: Dataset
    tools: ToolResults
    interpretation: Interpretation
    literature: VerifiedLiterature
    hypotheses: list[Hypothesis]
    critique: critic.Critique
    additional_analysis: list[AdditionalAnalysis]
    used_methods: tuple[str, ...]
    result: InvestigationResult


def run_investigation(
    status: InvestigationStatus,
    root: Path,
    progress: Progress,
) -> InvestigationResult:
    run_id = status.investigation_id

    def emit(
        stage: Stage,
        message: str,
        agent: AgentRole | None,
        iteration: int,
        tool: ToolName | None = None,
        result_reference: str | None = None,
    ) -> None:
        record(
            run_id,
            "state",
            stage,
            iteration,
            agent=agent,
            tool=tool,
            message=message,
            result_reference=result_reference,
        )
        progress(
            stage,
            message,
            WorkflowTrace(
                agent=agent,
                iteration=iteration,
                tool=tool,
                result_reference=result_reference,
            ),
        )

    def execute(
        role: AgentRole,
        iteration: int,
        name: ToolName,
        stage: Stage,
        reference: str,
        action: Callable[[], T],
    ) -> T:
        with workflow_span(
            run_id, "permission", iteration, "guardrail", agent=role, tool=name
        ):
            require_tool_permission(role, name)
        emit(stage, f"Running {name}", role, iteration, name)
        with workflow_span(
            run_id, name, iteration, "tool", agent=role, result_reference=reference
        ):
            result = action()
        emit(stage, f"Completed {name}", role, iteration, name, reference)
        return result

    def plan(state: WorkflowState) -> WorkflowState:
        with workflow_span(status.investigation_id, "research_manager", 0):
            decision = manager.plan_investigation(status.request)
        emit("research_manager", decision.task, "research_manager", 0)
        return {"plan": decision}

    def analyze(state: WorkflowState) -> WorkflowState:
        def run_tool(
            name: ToolName, stage: Stage, ref: str, action: Callable[[], T]
        ) -> T:
            return execute("data_scientist", 0, name, stage, ref, action)

        with workflow_span(status.investigation_id, "data_scientist", 0):
            curve, dataset, tools = data_scientist.analyze(
                root, state["plan"].target_id, run_tool
            )
        with workflow_span(run_id, "tool_results", 0, "guardrail"):
            validate_tool_results(dataset, tools)
        record(
            run_id,
            "decision",
            "transit_screen",
            0,
            supported=tools.transit_search.candidate_supported,
            source_sha256=dataset.curve_sha256,
            result_reference="#/tools/transit_search",
        )
        return {"curve": curve, "dataset": dataset, "tools": tools}

    def interpret(state: WorkflowState) -> WorkflowState:
        emit(
            "signal_analyst", "Interpreting validated tool results", "signal_analyst", 0
        )
        with workflow_span(status.investigation_id, "signal_analyst", 0):
            interpretation = signal_analyst.interpret_signal(
                state["tools"].transit_search.candidate_supported
            )
        return {"interpretation": interpretation}

    def literature(state: WorkflowState) -> WorkflowState:
        emit(
            "literature_agent",
            "Retrieving and checking literature",
            "literature_agent",
            0,
        )
        supported = state["tools"].transit_search.candidate_supported
        with workflow_span(status.investigation_id, "literature_agent", 0):
            search = execute(
                "literature_agent",
                0,
                "search_literature",
                "literature_agent",
                "#/report/literature_evidence",
                lambda: literature_agent.retrieve_literature(supported),
            )
            record(
                run_id,
                "retrieval",
                "literature",
                0,
                candidate_supported=supported,
                candidates=[item.evidence.evidence_id for item in search.candidates],
                leads=len(search.leads),
                warnings=len(search.warnings),
            )
            verified = execute(
                "literature_agent",
                0,
                "verify_citations",
                "literature_agent",
                "#/report/citation_checks",
                lambda: verify_citations(
                    search, hypothesis_agent.supported_claim_ids(supported)
                ),
            )
            for check in verified.checks:
                record(
                    run_id,
                    "guardrail",
                    "citation",
                    0,
                    "blocked" if check.status == "rejected" else "completed",
                    reference_id=check.reference_id,
                    status=check.status,
                )
        return {"literature": verified}

    def hypothesize(state: WorkflowState) -> WorkflowState:
        iteration = len(state["used_methods"])
        diagnostic = state["tools"].odd_even_depth
        emit(
            "hypothesis_agent",
            "Proposing competing explanations",
            "hypothesis_agent",
            iteration,
        )
        with workflow_span(status.investigation_id, "hypothesis_agent", iteration):
            hypotheses = hypothesis_agent.propose_hypotheses(
                state["tools"].transit_search.candidate_supported,
                diagnostic.absolute_difference_snr if diagnostic else None,
            )
        return {"hypotheses": hypotheses}

    def review(state: WorkflowState) -> WorkflowState:
        iteration = len(state["used_methods"])
        emit(
            "critic",
            "Reviewing explanations and outstanding uncertainties",
            "critic",
            iteration,
        )
        with workflow_span(status.investigation_id, "critic", iteration):
            decision = critic.critique(
                state["hypotheses"], state["tools"].odd_even_depth
            )
        record(
            run_id,
            "decision",
            "critic",
            iteration,
            disposition=decision.finding.disposition,
            hypothesis=decision.finding.hypothesis_id,
            reason=decision.finding.issue,
        )
        allowed = decision.request is None or allow_reanalysis(
            decision.request, state["used_methods"]
        )
        if decision.request:
            record(
                run_id,
                "guardrail",
                "iteration_budget",
                iteration,
                "completed" if allowed else "blocked",
                method=decision.request.method,
            )
        if decision.request and not allowed:
            emit(
                "critic",
                "Rejected repeated or over-budget re-analysis",
                "critic",
                iteration,
            )
            request = decision.request
            blocked = AdditionalAnalysis(
                method=request.method, reason=request.reason, status="blocked"
            )
            return {
                "critique": critic.Critique(
                    decision.finding.model_copy(update={"disposition": "blocked"})
                ),
                "additional_analysis": [*state["additional_analysis"], blocked],
            }
        if decision.request:
            emit("critic", decision.request.reason, "critic", iteration)
        return {"critique": decision}

    def reanalyze(state: WorkflowState) -> WorkflowState:
        request = state["critique"].request
        if request is None or not allow_reanalysis(request, state["used_methods"]):
            raise RuntimeError("Unapproved critic re-analysis")
        used = (*state["used_methods"], request.method)

        def run_tool(
            name: ToolName, stage: Stage, ref: str, action: Callable[[], T]
        ) -> T:
            return execute("data_scientist", len(used), name, stage, ref, action)

        with workflow_span(status.investigation_id, "data_scientist", len(used)):
            tools = data_scientist.reanalyze(state["curve"], state["tools"], run_tool)
        with workflow_span(run_id, "tool_results", len(used), "guardrail"):
            validate_tool_results(state["dataset"], tools)
        diagnostic = tools.odd_even_depth
        outcome = (
            "completed"
            if diagnostic and diagnostic.absolute_difference_snr is not None
            else "inconclusive"
        )
        return {
            "tools": tools,
            "used_methods": used,
            "additional_analysis": [
                *state["additional_analysis"],
                AdditionalAnalysis(
                    method=request.method,
                    reason=request.reason,
                    status=outcome,
                    result_reference="#/tools/odd_even_depth",
                ),
            ],
        }

    def report(state: WorkflowState) -> WorkflowOutput:
        iteration = len(state["used_methods"])
        emit(
            "report",
            "Validating linked observations and assembling the report",
            None,
            iteration,
        )
        with workflow_span(status.investigation_id, "report", iteration):
            tool_results = state["tools"]
            report_data = build_report(status, state["dataset"], tool_results)
            interpretation = state["interpretation"]
            report_data.signal_characterization = [interpretation]
            literature = state["literature"]
            report_data.literature_evidence = literature.evidence
            report_data.references.extend(literature.references)
            report_data.citation_checks = literature.checks
            warnings = list(literature.warnings)
            if not literature.evidence:
                warnings.append(
                    "No methodological evidence passed citation verification."
                )
            if any(check.status == "rejected" for check in literature.checks):
                warnings.append(
                    "Unverified citation candidates were excluded. See citation checks."
                )
            report_data.uncertainties_and_limitations.extend(
                Limitation(affected_quantity="literature evidence", rationale=warning)
                for warning in warnings
            )
            report_data.candidate_hypotheses = state["hypotheses"]
            report_data.critic_findings = [state["critique"].finding]
            report_data.additional_analysis = state["additional_analysis"]
            report_data.conclusions = [
                Conclusion(
                    statement=interpretation.statement,
                    support_ids=interpretation.observation_ids,
                    confidence=interpretation.confidence,
                    abstention=interpretation.abstention,
                )
            ]
            with workflow_span(run_id, "assessment", iteration, "guardrail"):
                validate_assessment(report_data, tool_results)
        return {"result": InvestigationResult(report=report_data, tools=tool_results)}

    def after_critic(state: WorkflowState) -> Literal["reanalysis", "report"]:
        return "reanalysis" if state["critique"].request else "report"

    graph = StateGraph(WorkflowState, output_schema=WorkflowOutput)
    graph.add_node("research_manager", plan)
    graph.add_node("data_scientist", analyze)
    graph.add_node("signal_analyst", interpret)
    graph.add_node("literature_agent", literature)
    graph.add_node("hypothesis_agent", hypothesize)
    graph.add_node("critic", review)
    graph.add_node("reanalysis", reanalyze)
    graph.add_node("report", report)
    graph.add_edge(START, "research_manager")
    graph.add_conditional_edges(
        "research_manager", lambda state: state["plan"].next_agent, ["data_scientist"]
    )
    graph.add_edge("data_scientist", "signal_analyst")
    graph.add_edge("signal_analyst", "literature_agent")
    graph.add_edge("literature_agent", "hypothesis_agent")
    graph.add_edge("hypothesis_agent", "critic")
    graph.add_conditional_edges("critic", after_critic)
    graph.add_edge("reanalysis", "hypothesis_agent")
    graph.add_edge("report", END)
    with workflow_span(
        run_id, "investigation", 0, "run", target_id=status.request.target_id
    ):
        output = graph.compile().invoke(
            {"used_methods": (), "additional_analysis": []},
            config={"recursion_limit": 16},
        )
    return output["result"]
