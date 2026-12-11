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
from app.guardrails.loop_control import allow_reanalysis
from app.guardrails.permissions import require_tool_permission
from app.guardrails.scientific_claims import validate_assessment
from app.observability.tracing import workflow_span
from app.schemas.events import AgentRole, ToolName, WorkflowTrace
from app.schemas.reports import (
    AdditionalAnalysis,
    Conclusion,
    Dataset,
    Evidence,
    Hypothesis,
    Interpretation,
    Reference,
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
    evidence: list[Evidence]
    references: list[Reference]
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
    def emit(
        stage: Stage,
        message: str,
        agent: AgentRole | None,
        iteration: int,
        tool: ToolName | None = None,
        result_reference: str | None = None,
    ) -> None:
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
        require_tool_permission(role, name)
        emit(stage, f"Running {name}", role, iteration, name)
        with workflow_span(status.investigation_id, name, iteration):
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
            "Selecting relevant methodology references",
            "literature_agent",
            0,
        )
        if not state["tools"].transit_search.candidate_supported:
            return {"evidence": [], "references": []}
        with workflow_span(status.investigation_id, "literature_agent", 0):
            evidence, references = execute(
                "literature_agent",
                0,
                "lookup_method_reference",
                "literature_agent",
                "#/report/literature_evidence",
                literature_agent.get_transit_method_evidence,
            )
        return {"evidence": evidence, "references": references}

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
        if decision.request and not allow_reanalysis(
            decision.request, state["used_methods"]
        ):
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
            report_data.literature_evidence = state["evidence"]
            report_data.references.extend(state["references"])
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
    output = graph.compile().invoke(
        {"used_methods": (), "additional_analysis": []},
        config={"recursion_limit": 16},
    )
    return output["result"]
