"""The role-to-tool allowlist used before every workflow tool invocation."""

from app.schemas.events import AgentRole, ToolName

TOOL_SCOPES: dict[AgentRole, frozenset[ToolName]] = {
    "research_manager": frozenset(),
    "data_scientist": frozenset(
        {
            "load_light_curve",
            "calculate_periodogram",
            "run_box_least_squares",
            "detect_anomalies",
            "extract_signal_features",
            "compare_odd_even_depth",
        }
    ),
    "signal_analyst": frozenset(),
    "literature_agent": frozenset({"search_literature", "verify_citations"}),
    "hypothesis_agent": frozenset(),
    "critic": frozenset(),
}


def require_tool_permission(agent: AgentRole, tool: ToolName) -> None:
    if tool not in TOOL_SCOPES[agent]:
        raise PermissionError(f"{agent} cannot invoke {tool}")
